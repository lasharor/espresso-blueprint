"""What a run of the blueprint does. Times are seconds; the defaults are: answer within 60, warm up 900,
reminder after another 900, off after another 300."""

import pytest

MIN = 60
ASK = "Do you want coffee? ☕"
READY = "Your coffee machine is warmed up and ready to brew! ☕"
SOON = "Your coffee machine will turn off soon! Last chance for coffee! ☕📴"
NO_SENSOR = "⚠️ Could not read the coffee machine power sensor, so the machine was switched off."
NO_SENSOR_CHOSEN = "⚠️ Wattage-based warm-up needs a power sensor, but none is selected, so the machine was switched off."
WATTAGE = {"warmup_mode": "wattage", "wattage_threshold": 10, "wattage_duration": 5}


def full_run(switched_on):
    """The switch calls and messages of a time-based run that switches on at this second."""
    ready = switched_on + 15 * MIN
    return (
        [(switched_on, "on"), (ready + 20 * MIN, "off")],
        [(ready, READY), (ready + 15 * MIN, SOON)],
    )


# ---- the question ----


async def test_no_answer_switches_on_after_a_minute(coffee):
    await coffee.start()
    await coffee.schedule()
    assert coffee.messages == [(0, ASK)]
    await coffee.until(55)
    assert coffee.switched == []
    await coffee.until(45 * MIN)
    switched, messages = full_run(60)
    assert coffee.switched == switched
    assert coffee.messages == [(0, ASK), *messages]


async def test_yes_switches_on_at_once(coffee):
    await coffee.start()
    await coffee.schedule()
    await coffee.until(10)
    await coffee.answer("YES")
    await coffee.until(45 * MIN)
    switched, messages = full_run(10)
    assert coffee.switched == switched
    assert coffee.messages == [(0, ASK), *messages]


async def test_no_stops_the_run(coffee):
    await coffee.start()
    await coffee.schedule()
    await coffee.until(10)
    await coffee.answer("NO")
    await coffee.until(60 * MIN)
    assert coffee.switched == []
    assert coffee.texts == [ASK]


async def test_no_question_when_the_machine_is_already_on(coffee):
    await coffee.start()
    await coffee.by_hand("on")
    await coffee.schedule()
    await coffee.until(60 * MIN)
    assert coffee.switched == [(35 * MIN, "off")]
    assert coffee.messages == [(15 * MIN, READY), (30 * MIN, SOON)]
    assert coffee.cleared == []


async def test_no_question_when_the_machine_is_already_on_in_wattage_mode(coffee):
    await coffee.start(**WATTAGE)
    await coffee.by_hand("on")
    await coffee.schedule()
    await coffee.until(60 * MIN)
    assert ASK not in coffee.texts
    assert coffee.switched == [(10 * MIN + 20 * MIN, "off")]
    assert coffee.messages[0] == (10 * MIN, READY)


def question_tag(coffee):
    asked = [c[2]["data"]["tag"] for c in coffee.push.mock_calls if c[2]["message"] == ASK]
    assert asked, "the question carries no tag"
    return asked[-1]


@pytest.mark.parametrize("action", ["YES", "NO", "IN_15", "IN_30"])
async def test_the_question_is_cleared_when_it_is_answered(coffee, action):
    await coffee.start()
    await coffee.schedule()
    await coffee.until(10)
    await coffee.answer(action)
    assert coffee.cleared == [(10, question_tag(coffee))]


async def test_the_question_is_cleared_when_nobody_answers(coffee):
    await coffee.start()
    await coffee.schedule()
    await coffee.until(30)
    assert coffee.cleared == []
    await coffee.until(2 * MIN)
    assert coffee.cleared == [(60, question_tag(coffee))]
    assert coffee.switched[0] == (60, "on")


async def test_clearing_the_question_does_not_delay_the_run(coffee):
    await coffee.start()
    await coffee.schedule()
    await coffee.answer("YES")
    await coffee.until(120 * MIN)
    switched, messages = full_run(0)
    assert coffee.switched == switched
    assert coffee.messages == [(0, ASK), *messages]


@pytest.mark.parametrize("action", ["YES", "NO", "IN_15", "IN_30", "UNRELATED"])
async def test_buttons_of_other_notifications_are_not_the_answer(coffee, action):
    await coffee.start()
    await coffee.schedule()
    await coffee.press(action)
    await coffee.press(f"{action}_other_automation_1")
    await coffee.until(30)
    assert coffee.switched == []
    await coffee.until(70)
    assert coffee.switched == [(60, "on")]


@pytest.mark.xfail(strict=False, reason="the machine is only switched on after the wait once pull request #7 is merged")
@pytest.mark.parametrize(("action", "minutes"), [("IN_15", 15), ("IN_30", 30)])
async def test_later_switches_on_after_the_wait(coffee, action, minutes):
    await coffee.start()
    await coffee.schedule()
    await coffee.until(10)
    await coffee.answer(action)
    on = 10 + minutes * MIN
    await coffee.until(on + 40 * MIN)
    switched, messages = full_run(on)
    assert coffee.switched == switched
    assert coffee.messages == [(0, ASK), *messages]


@pytest.mark.parametrize(("action", "minutes"), [("IN_15", 15), ("IN_30", 30)])
async def test_later_does_not_switch_on_when_the_person_has_left(coffee, action, minutes):
    await coffee.start()
    await coffee.schedule()
    await coffee.answer(action)
    await coffee.until(5 * MIN)
    await coffee._set("person.test", "not_home")
    await coffee.until(120 * MIN)
    assert coffee.switched == []
    assert coffee.texts == [ASK]


@pytest.mark.parametrize(("action", "minutes"), [("IN_15", 15), ("IN_30", 30)])
async def test_later_waits_before_the_warm_up(coffee, action, minutes):
    await coffee.start()
    await coffee.schedule()
    await coffee.until(10)
    await coffee.answer(action)
    ready = 10 + minutes * MIN + 15 * MIN
    await coffee.until(ready - 5)
    assert coffee.texts == [ASK]
    await coffee.until(ready)
    assert coffee.messages == [(0, ASK), (ready, READY)]


# ---- who is home ----


async def test_nothing_happens_when_nobody_is_home(coffee):
    await coffee.start(person="not_home", manual_trigger=True)
    await coffee.schedule()
    await coffee.by_hand("on")
    await coffee.until(45 * MIN)
    assert coffee.switched == []
    assert coffee.messages == []


# ---- switching by hand ----


async def test_switch_on_by_hand_starts_without_a_question(coffee):
    await coffee.start(manual_trigger=True)
    await coffee.by_hand("on")
    await coffee.until(45 * MIN)
    switched, messages = full_run(0)
    assert coffee.switched == switched
    assert coffee.messages == messages


async def test_switch_on_by_hand_is_ignored_when_the_option_is_off(coffee):
    await coffee.start()
    await coffee.by_hand("on")
    await coffee.until(45 * MIN)
    assert coffee.switched == []
    assert coffee.messages == []


@pytest.mark.parametrize("before", ["unavailable", "unknown"])
async def test_switch_coming_back_is_not_a_switch_on_by_hand(coffee, before):
    await coffee.start(manual_trigger=True)
    await coffee.by_hand(before)
    await coffee.by_hand("on")
    await coffee.until(45 * MIN)
    assert coffee.switched == []
    assert coffee.messages == []


async def test_switch_coming_back_during_a_run_does_not_restart_it(coffee):
    await coffee.start(manual_trigger=True)
    await coffee.by_hand("on")
    await coffee.until(5 * MIN)
    await coffee.by_hand("unavailable")
    await coffee.by_hand("on")
    await coffee.until(45 * MIN)
    switched, messages = full_run(0)
    assert coffee.switched == switched
    assert coffee.messages == messages


async def test_switch_on_by_another_automation_is_ignored(coffee):
    await coffee.start(manual_trigger=True)
    await coffee.by_another_automation("on")
    await coffee.until(45 * MIN)
    assert coffee.switched == []
    assert coffee.messages == []


async def test_switch_off_stops_the_run_when_detection_is_on(coffee):
    await coffee.start(manual_shutoff_detection=True)
    await coffee.schedule()
    await coffee.answer("YES")
    await coffee.until(5 * MIN)
    await coffee.by_hand("off")
    await coffee.until(60 * MIN)
    assert coffee.switched == [(0, "on")]
    assert coffee.texts == [ASK]


async def test_switch_off_stops_the_run_when_the_person_has_left(coffee):
    await coffee.start(manual_shutoff_detection=True)
    await coffee.schedule()
    await coffee.answer("YES")
    await coffee.until(2 * MIN)
    await coffee._set("person.test", "not_home")
    await coffee.until(5 * MIN)
    await coffee.by_hand("off")
    await coffee.until(60 * MIN)
    assert coffee.switched == [(0, "on")]
    assert coffee.texts == [ASK]


async def test_a_run_still_needs_the_person_home_with_detection_on(coffee):
    await coffee.start(person="not_home", manual_trigger=True, manual_shutoff_detection=True)
    await coffee.schedule()
    await coffee.by_hand("on")
    await coffee.until(45 * MIN)
    assert coffee.switched == []
    assert coffee.messages == []


async def test_switch_off_does_not_stop_the_run_when_detection_is_off(coffee):
    await coffee.start()
    await coffee.schedule()
    await coffee.answer("YES")
    await coffee.until(5 * MIN)
    await coffee.by_hand("off")
    await coffee.until(45 * MIN)
    assert coffee.texts == [ASK, READY, SOON]


async def test_switching_off_at_the_end_does_not_start_again(coffee):
    await coffee.start(manual_trigger=True, manual_shutoff_detection=True)
    await coffee.schedule()
    await coffee.answer("YES")
    await coffee.until(120 * MIN)
    switched, messages = full_run(0)
    assert coffee.switched == switched
    assert coffee.messages == [(0, ASK), *messages]


# ---- warm-up ----


async def test_time_warm_up_waits_for_the_chosen_delay(coffee):
    await coffee.start(manual_trigger=True, warmup_delay="00:03:00", second_delay="00:02:00", final_delay="00:01:00")
    await coffee.by_hand("on")
    await coffee.until(10 * MIN)
    assert coffee.messages == [(3 * MIN, READY), (5 * MIN, SOON)]
    assert coffee.switched[-1] == (6 * MIN, "off")


async def started_on_wattage(coffee, power="0"):
    await coffee.start(power=power, **WATTAGE)
    await coffee.schedule()
    await coffee.answer("YES")


async def test_wattage_is_ready_after_the_power_stays_low(coffee):
    await started_on_wattage(coffee)
    await coffee.until(30)
    await coffee.power("1200")
    await coffee.until(10 * MIN)
    await coffee.power("2")
    await coffee.until(15 * MIN - 5)
    assert coffee.texts == [ASK]
    await coffee.until(15 * MIN)
    assert coffee.messages[-1] == (15 * MIN, READY)


async def test_time_warm_up_works_without_a_power_sensor(coffee):
    await coffee.start(wattage_sensor=[], manual_trigger=True)
    await coffee.by_hand("on")
    await coffee.until(45 * MIN)
    switched, messages = full_run(0)
    assert coffee.switched == switched
    assert coffee.messages == messages


async def test_wattage_without_a_power_sensor_switches_off(coffee):
    await coffee.start(wattage_sensor=[], warmup_mode="wattage")
    await coffee.schedule()
    await coffee.answer("YES")
    await coffee.until(45 * MIN)
    assert coffee.switched == [(0, "on"), (0, "off")]
    assert coffee.messages[-1][1] == NO_SENSOR_CHOSEN


async def test_wattage_a_machine_that_is_already_heating_is_waited_for(coffee):
    await started_on_wattage(coffee, power="1200")
    await coffee.until(12 * MIN)
    assert coffee.texts == [ASK]
    await coffee.power("2")
    await coffee.until(17 * MIN - 5)
    assert coffee.texts == [ASK]
    await coffee.until(17 * MIN)
    assert coffee.messages[-1] == (17 * MIN, READY)


async def test_wattage_a_machine_that_stays_hot_stops_waiting_after_45_minutes(coffee):
    await started_on_wattage(coffee, power="1200")
    await coffee.until(46 * MIN)
    assert coffee.messages[-1] == (45 * MIN, READY)


async def test_wattage_a_new_heating_pulse_restarts_the_wait(coffee):
    await started_on_wattage(coffee)
    await coffee.until(30)
    await coffee.power("1200")
    await coffee.until(5 * MIN)
    await coffee.power("2")
    await coffee.until(9 * MIN)
    await coffee.power("1200")
    await coffee.until(12 * MIN)
    await coffee.power("2")
    await coffee.until(17 * MIN - 5)
    assert coffee.texts == [ASK]
    await coffee.until(17 * MIN)
    assert coffee.messages[-1] == (17 * MIN, READY)


async def test_wattage_stops_waiting_after_45_minutes_of_heating(coffee):
    await started_on_wattage(coffee)
    await coffee.until(30)
    await coffee.power("1200")
    await coffee.until(30 + 45 * MIN - 5)
    assert coffee.texts == [ASK]
    await coffee.until(30 + 45 * MIN)
    assert coffee.messages[-1] == (30 + 45 * MIN, READY)


async def test_wattage_without_a_rise_waits_the_duration_after_five_minutes(coffee):
    await started_on_wattage(coffee)
    await coffee.until(10 * MIN - 5)
    assert coffee.texts == [ASK]
    await coffee.until(10 * MIN)
    assert coffee.messages[-1] == (10 * MIN, READY)


@pytest.mark.parametrize("reading", ["unavailable", "unknown"])
async def test_wattage_without_a_reading_switches_off(coffee, reading):
    await started_on_wattage(coffee, power=reading)
    await coffee.until(60 * MIN)
    assert coffee.switched == [(0, "on"), (5 * MIN, "off")]
    assert coffee.messages == [(0, ASK), (5 * MIN, NO_SENSOR)]
