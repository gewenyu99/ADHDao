import asyncio
from collections import Counter
import unittest


class FakeClock:
    def __init__(self, now=0, wakes_late_by=0):
        self.now = now
        self.wakes_late_by = wakes_late_by

    def wait(self, milliseconds):
        self.now += milliseconds + self.wakes_late_by


def retry_within_deadline(clock, send, wait):
    usable_until, minimum_attempt = 500 - 50, 80
    if usable_until - clock.now - wait < minimum_attempt:
        return
    clock.wait(wait)
    remaining = usable_until - clock.now
    if remaining >= minimum_attempt:
        send(remaining)


def retry_forgetting_the_wait(clock, send, wait):
    if 500 - 50 - clock.now >= 80:
        clock.wait(wait)
        send(500 - 50 - clock.now)


def retry_forgetting_the_reserve(clock, send, wait):
    if 500 - clock.now - wait >= 80:
        clock.wait(wait)
        send(500 - clock.now)


def retry_without_rechecking(clock, send, wait):
    if 500 - 50 - clock.now - wait >= 80:
        clock.wait(wait)
        send(500 - 50 - clock.now)


def retry_with_its_own_timeout(clock, send, wait):
    if 500 - 50 - clock.now - wait >= 80:
        clock.wait(wait)
        if 500 - 50 - clock.now >= 80:
            send(200)


class AttemptCap:
    def __init__(self, limit):
        self.left = limit

    def permit(self):
        self.left -= 1
        return self.left >= 0


def nested_call(layers, send, permit):
    if not layers:
        return send() if permit() else "stopped"
    for _ in range(layers[0]):
        outcome = nested_call(layers[1:], send, permit)
        if outcome != "transient":
            return outcome
    return "transient"


def one_cap_per_operation(limit):
    return AttemptCap(limit).permit


def new_cap_per_attempt(limit):
    return lambda: AttemptCap(limit).permit()


class RetryAllowance:
    def __init__(self, clock, percent=10, window=1000, caller_percent=80):
        self.clock = clock
        self.percent = percent
        self.window = window
        self.caller_percent = caller_percent
        self.originals = Counter()
        self.retries = Counter()

    def period(self):
        return self.clock.now // self.window

    def record_original(self, caller):
        self.originals[self.period()] += 1

    def permit(self, caller):
        period = self.period()
        limit = self.originals[period] * self.percent // 100
        caller_limit = limit * self.caller_percent // 100
        if self.retries[period] >= limit or self.retries[period, caller] >= caller_limit:
            return False
        self.retries[period] += 1
        self.retries[period, caller] += 1
        return True


class UnfairAllowance(RetryAllowance):
    def __init__(self, clock):
        super().__init__(clock, caller_percent=100)


class FixedAllowancePerCaller:
    def __init__(self, clock):
        self.clock = clock
        self.retries = Counter()

    def record_original(self, caller):
        pass

    def permit(self, caller):
        key = self.clock.now // 1000, caller
        self.retries[key] += 1
        return self.retries[key] <= 10


class AllowanceOverTwoWindows(RetryAllowance):
    def __init__(self, clock):
        super().__init__(clock, window=2000)


class AllowanceSavedUpWhileQuiet(RetryAllowance):
    def period(self):
        return 0


def full_jitter(retry, draw, minimum=0, base=100, cap=500):
    return minimum + draw(0, min(cap, base * 2 ** retry))


def exponential_without_jitter(retry, draw, minimum=0):
    return minimum + min(500, 100 * 2 ** retry)


def jitter_without_cap(retry, draw, minimum=0):
    return minimum + draw(0, 100 * 2 ** retry)


def jitter_ignoring_the_server(retry, draw, minimum=0):
    return draw(0, min(500, 100 * 2 ** retry))


def jitter_with_the_server_delay_capped(retry, draw, minimum=0):
    return min(500, full_jitter(retry, draw, minimum))


def jitter_bunched_at_the_minimum(retry, draw, minimum=0):
    return max(minimum, draw(0, min(500, 100 * 2 ** retry)))


class FakeTimer:
    def __init__(self):
        self.now = 0
        self.scheduled = {}

    async def wait(self, milliseconds):
        due = asyncio.get_running_loop().create_future()
        self.scheduled[due] = self.now + milliseconds
        try:
            await due
        finally:
            self.scheduled.pop(due, None)

    def advance(self, milliseconds):
        self.now += milliseconds
        for due, at in list(self.scheduled.items()):
            if at <= self.now and not due.done():
                due.set_result(None)


async def settle():
    loop = asyncio.get_running_loop()
    for _ in range(10):
        turn = loop.create_future()
        loop.call_soon(turn.set_result, None)
        await turn


class RetryingCall:
    def __init__(self):
        self.pool = asyncio.Semaphore(1)
        self.timer = FakeTimer()
        self.reply = asyncio.Event()
        self.reached = {phase: asyncio.Event() for phase in ("queued", "active", "backoff")}
        self.sends = 0
        self.running = 0

    async def send(self):
        self.sends += 1
        self.running += 1
        self.reached["active"].set()
        try:
            await self.reply.wait()
        finally:
            self.running -= 1

    async def attempt(self):
        self.reached["queued"].set()
        async with self.pool:
            await self.send()

    async def run(self):
        await self.attempt()
        self.reached["backoff"].set()
        await self.timer.wait(100)
        await self.attempt()


class CallerLeavesWorkerRuns(RetryingCall):
    async def run(self):
        await asyncio.shield(super().run())


class ConnectionLostOnCancel(RetryingCall):
    async def attempt(self):
        self.reached["queued"].set()
        await self.pool.acquire()
        await self.send()
        self.pool.release()


class SendOutlivesItsConnection(RetryingCall):
    async def attempt(self):
        self.reached["queued"].set()
        async with self.pool:
            await asyncio.shield(self.send())


class ReleasesWithoutHolding(RetryingCall):
    async def attempt(self):
        self.reached["queued"].set()
        try:
            await self.pool.acquire()
            await self.send()
        finally:
            self.pool.release()


class SendsWhenCancelledInQueue(RetryingCall):
    async def attempt(self):
        self.reached["queued"].set()
        try:
            await self.pool.acquire()
        except asyncio.CancelledError:
            await self.send()
            raise
        try:
            await self.send()
        finally:
            self.pool.release()


class GivesUpAfterBackoff(RetryingCall):
    async def run(self):
        await self.attempt()
        await self.timer.wait(100)


class Resource:
    def __init__(self):
        self.owner = 0
        self.value = "initial"

    def start_attempt(self):
        self.owner += 1
        return self.owner

    def publish(self, attempt, value):
        if attempt != self.owner:
            return False
        self.value = value
        return True


class ResourceTrustingAnyAttempt(Resource):
    def publish(self, attempt, value):
        self.value = value
        return True


class Provider:
    def __init__(self, first_outcome, receipt_visible=True):
        self.first_outcome = first_outcome
        self.receipt_visible = receipt_visible
        self.calls = 0
        self.effects = []

    def charge(self, operation):
        self.calls += 1
        if self.first_outcome == "rejected":
            return "rejected"
        if self.calls == 1 and self.first_outcome == "rolled back":
            return "rolled back"
        self.effects.append(operation)
        if self.calls == 1 and self.first_outcome == "lost reply":
            return "unknown"
        return "charged"

    def find(self, operation):
        return "charged" if self.receipt_visible and operation in self.effects else "unknown"


def settle_then_retry(provider):
    outcome = provider.charge("order-1")
    if outcome == "rolled back":
        return provider.charge("order-1")
    if outcome == "unknown":
        return provider.find("order-1")
    return outcome


def retry_every_failure(provider):
    outcome = provider.charge("order-1")
    return outcome if outcome == "charged" else provider.charge("order-1")


def resend_when_the_lookup_is_empty(provider):
    outcome = settle_then_retry(provider)
    return provider.charge("order-1") if outcome == "unknown" else outcome


def retry_rollback_as_a_new_order(provider):
    outcome = provider.charge("order-1")
    return provider.charge("order-2") if outcome == "rolled back" else outcome


class RetryTests(unittest.TestCase):
    def assert_rejects(self, message, check, *arguments):
        with self.assertRaisesRegex(AssertionError, message):
            check(*arguments)

    def check_deadline(self, retry, spent, late, expected_timeouts, expected_now):
        clock, timeouts = FakeClock(spent, late), []
        retry(clock, timeouts.append, 100)
        self.assertEqual(timeouts, expected_timeouts, "wrong retry calls")
        self.assertEqual(clock.now, expected_now, "waited for nothing")

    def test_retry_runs_only_when_the_remaining_time_fits(self):
        too_late = 320, 0, [], 320
        just_fits = 270, 0, [80], 370
        just_misses = 271, 0, [], 271
        wakes_late = 270, 1, [], 371
        for case in (too_late, just_fits, just_misses, wakes_late):
            with self.subTest(case=case):
                self.check_deadline(retry_within_deadline, *case)
        for broken, case in (
            (retry_forgetting_the_wait, too_late),
            (retry_forgetting_the_reserve, too_late),
            (retry_without_rechecking, wakes_late),
            (retry_with_its_own_timeout, just_fits),
        ):
            with self.subTest(broken=broken.__name__):
                self.assert_rejects("wrong retry calls", self.check_deadline, broken, *case)

    def count_calls(self, permit, outcome="transient"):
        calls = []

        def send():
            calls.append(outcome)
            return outcome

        nested_call([3, 3, 3, 3], send, permit)
        return len(calls)

    def check_operation_cap(self, cap):
        self.assertEqual(self.count_calls(cap(5)), 5, "cap exceeded")

    def test_nested_retries_reach_81_calls_without_a_shared_cap(self):
        self.assertEqual(self.count_calls(lambda: True), 81)
        self.assertEqual(self.count_calls(lambda: True, "permanent"), 1)
        self.check_operation_cap(one_cap_per_operation)
        self.assert_rejects("cap exceeded", self.check_operation_cap, new_cap_per_attempt)

    def check_shared_allowance(self, policy):
        clock = FakeClock()
        allowance = policy(clock)
        for period, failing in (("first failure", True), ("quiet", False), ("still quiet", False), ("second failure", True)):
            for caller, originals in (("large", 90), ("small", 10)):
                for _ in range(originals):
                    allowance.record_original(caller)
            granted = Counter()
            for caller, failures in (("large", 90), ("small", 10)):
                granted[caller] = sum(allowance.permit(caller) for _ in range(failures if failing else 0))
            if failing:
                self.assertGreater(granted["small"], 0, f"small caller starved in {period}")
                self.assertEqual(sum(granted.values()), 10, f"wrong total in {period}")
            clock.wait(1000)

    def test_two_callers_share_one_retry_allowance(self):
        self.check_shared_allowance(RetryAllowance)
        self.assert_rejects("wrong total in first failure", self.check_shared_allowance, FixedAllowancePerCaller)
        self.assert_rejects("small caller starved in first failure", self.check_shared_allowance, UnfairAllowance)
        self.assert_rejects("wrong total in second failure", self.check_shared_allowance, AllowanceSavedUpWhileQuiet)
        self.assert_rejects("wrong total in second failure", self.check_shared_allowance, AllowanceOverTwoWindows)

    def check_jitter(self, delay):
        def lowest(low, high):
            return low

        def highest(low, high):
            return high

        self.assertEqual([delay(i, lowest) for i in range(5)], [0] * 5, "wrong lower bound")
        self.assertEqual([delay(i, highest) for i in range(5)], [100, 200, 400, 500, 500], "wrong upper bound")
        self.assertEqual(delay(1, lowest, 2000), 2000, "server minimum ignored")
        early, later = (delay(1, lambda low, high, part=part: low + (high - low) * part, 250) for part in (0.25, 0.75))
        self.assertGreaterEqual(min(early, later), 250, "server minimum ignored")
        self.assertNotEqual(early, later, "clients bunched together")

    def test_full_jitter_stays_in_bounds_and_respects_the_server(self):
        self.check_jitter(full_jitter)
        for message, broken in (
            ("wrong lower bound", exponential_without_jitter),
            ("wrong upper bound", jitter_without_cap),
            ("server minimum ignored", jitter_ignoring_the_server),
            ("server minimum ignored", jitter_with_the_server_delay_capped),
            ("clients bunched together", jitter_bunched_at_the_minimum),
        ):
            with self.subTest(broken=broken.__name__):
                self.assert_rejects(message, self.check_jitter, broken)

    def check_cancellation(self, policy, phase):
        async def scenario():
            call = policy()
            if phase == "queued":
                await call.pool.acquire()
            if phase == "backoff":
                call.reply.set()
            caller = asyncio.create_task(call.run())
            await asyncio.wait_for(call.reached[phase].wait(), 5)
            await settle()
            sends_before = call.sends
            self.assertEqual(sends_before, 0 if phase == "queued" else 1)
            self.assertEqual(len(call.timer.scheduled), 1 if phase == "backoff" else 0)
            caller.cancel()
            await settle()
            self.assertTrue(caller.cancelled(), "caller still waiting")
            if phase == "queued":
                self.assertTrue(call.pool.locked(), "released a connection held by another")
                call.pool.release()
            await settle()
            self.assertFalse(call.timer.scheduled, "retry still scheduled")
            self.assertEqual(call.sends, sends_before, "sent after cancellation")
            self.assertFalse(call.pool.locked(), "connection kept")
            self.assertEqual(call.running, 0, "send still running")
            call.reply.set()
            call.timer.advance(1000)
            await settle()
            self.assertEqual(call.sends, sends_before, "sent after cancellation")

        asyncio.run(scenario())

    def test_cancellation_stops_work_and_returns_the_connection(self):
        for phase in ("queued", "active", "backoff"):
            with self.subTest(phase=phase):
                self.check_cancellation(RetryingCall, phase)
        for message, broken, phase in (
            ("sent after cancellation", CallerLeavesWorkerRuns, "queued"),
            ("connection kept", CallerLeavesWorkerRuns, "active"),
            ("retry still scheduled", CallerLeavesWorkerRuns, "backoff"),
            ("connection kept", ConnectionLostOnCancel, "active"),
            ("send still running", SendOutlivesItsConnection, "active"),
            ("released a connection held by another", ReleasesWithoutHolding, "queued"),
            ("caller still waiting", SendsWhenCancelledInQueue, "queued"),
        ):
            with self.subTest(broken=broken.__name__, phase=phase):
                self.assert_rejects(message, self.check_cancellation, broken, phase)

    def check_uncancelled_retry(self, policy):
        async def scenario():
            call = policy()
            call.reply.set()
            caller = asyncio.create_task(call.run())
            await settle()
            call.timer.advance(99)
            await settle()
            self.assertEqual(call.sends, 1, "retried early")
            call.timer.advance(1)
            await settle()
            self.assertEqual(call.sends, 2, "retry never sent")
            self.assertTrue(caller.done())

        asyncio.run(scenario())

    def test_retry_runs_after_backoff_without_cancellation(self):
        self.check_uncancelled_retry(RetryingCall)
        self.assert_rejects("retry never sent", self.check_uncancelled_retry, GivesUpAfterBackoff)

    def check_late_completion(self, policy):
        resource = policy()
        old, new = resource.start_attempt(), resource.start_attempt()
        self.assertTrue(resource.publish(new, "new"))
        self.assertFalse(resource.publish(old, "old"), "late result accepted")
        self.assertEqual(resource.value, "new")

    def test_late_completion_cannot_overwrite_newer_state(self):
        self.check_late_completion(Resource)
        self.assert_rejects("late result accepted", self.check_late_completion, ResourceTrustingAnyAttempt)

    def check_replay(self, policy, first_outcome, receipt_visible, expected):
        provider = Provider(first_outcome, receipt_visible)
        reply = policy(provider)
        self.assertEqual((reply, provider.calls, provider.effects), expected, "unsafe replay")

    def test_failure_kind_decides_whether_to_repeat(self):
        rejected = "rejected", True, ("rejected", 1, [])
        rolled_back = "rolled back", True, ("charged", 2, ["order-1"])
        lost_reply = "lost reply", True, ("charged", 1, ["order-1"])
        empty_lookup = "lost reply", False, ("unknown", 1, ["order-1"])
        for case in (rejected, rolled_back, lost_reply, empty_lookup):
            with self.subTest(case=case):
                self.check_replay(settle_then_retry, *case)
        for broken, case in (
            (retry_every_failure, rejected),
            (retry_every_failure, lost_reply),
            (resend_when_the_lookup_is_empty, empty_lookup),
            (retry_rollback_as_a_new_order, rolled_back),
        ):
            with self.subTest(broken=broken.__name__, case=case):
                self.assert_rejects("unsafe replay", self.check_replay, broken, *case)


if __name__ == "__main__":
    unittest.main()
