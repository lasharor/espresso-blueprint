"""Runs espresso.yaml in a Home Assistant test instance with a registered companion app."""

import asyncio
import os
import shutil
from datetime import timedelta
from pathlib import Path

import pytest
from homeassistant.core import Context
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

# BLUEPRINT points the tests at another copy of the blueprint, for example to see that a test fails on a broken one.
BLUEPRINT = Path(os.environ.get("BLUEPRINT") or Path(__file__).parent.parent / "espresso.yaml")

PUSH_URL = "https://push.example.invalid/send"
SWITCH = "switch.coffee"
PERSON = "person.test"
SCHEDULE = "schedule.coffee"
POWER = "sensor.coffee_power"
# Spaces, brackets, an apostrophe and accents: the notify action is derived from this name.
DEVICE_NAME = "Zoë's Phone (2) – Küche"
STEP = 5  # seconds the clock moves at a time


class Coffee:
    """One automation made from the blueprint, and what it did. Times are seconds since it was created."""

    def __init__(self, hass, aioclient_mock, freezer):
        self.hass = hass
        self.push = aioclient_mock
        self.freezer = freezer
        self.switched = []  # (second, "on" or "off"): what the automation did to the switch
        self._messages = []  # (second, text)
        self.cleared = []  # (second, tag): questions taken off the phone again
        self._read = 0

    async def start(self, power="0", person="home", **inputs):
        hass = self.hass
        self.push.post(
            PUSH_URL,
            status=201,
            json={"rateLimits": {"successful": 1, "maximum": 500, "errors": 0, "resetsAt": "2030-01-01T00:00:00Z"}},
        )
        entry = MockConfigEntry(
            domain="mobile_app",
            unique_id="dev1",
            title=DEVICE_NAME,
            data={
                "app_id": "test.app",
                "app_name": "Test",
                "app_version": "1",
                "device_id": "dev1",
                "device_name": DEVICE_NAME,
                "manufacturer": "Test",
                "model": "Phone",
                "os_name": "Android",
                "os_version": "15",
                "supports_encryption": False,
                "app_data": {"push_token": "token", "push_url": PUSH_URL},
                "user_id": "user1",
                "webhook_id": "webhook1",
                "secret": "secret",
            },
        )
        entry.add_to_hass(hass)
        assert await async_setup_component(hass, "mobile_app", {})
        await hass.async_block_till_done()
        registry = dr.async_get(hass)
        device = dr.async_entries_for_config_entry(registry, entry.entry_id)[0]
        # A name given in Home Assistant must not change which notify action is called.
        registry.async_update_device(device.id, name_by_user="Kitchen phone")

        async def switch_service(call):
            value = "on" if call.service == "turn_on" else "off"
            self.switched.append((self.now, value))
            hass.states.async_set(SWITCH, value, context=call.context)

        for service in ("turn_on", "turn_off"):
            hass.services.async_register("switch", service, switch_service)
        hass.states.async_set(SWITCH, "off")
        hass.states.async_set(PERSON, person)
        hass.states.async_set(SCHEDULE, "off")
        hass.states.async_set(POWER, power)

        self.began = dt_util.utcnow()
        config = {
            "coffee_switch": SWITCH,
            "person_home": PERSON,
            "notification_device": device.id,
            "schedule_entity": SCHEDULE,
            "wattage_sensor": POWER,
            **inputs,
        }
        assert await async_setup_component(
            hass,
            "automation",
            {"automation": {"id": "coffee", "alias": "coffee", "use_blueprint": {"path": "test/espresso.yaml", "input": config}}},
        )
        await hass.async_block_till_done()
        assert hass.states.get("automation.coffee").state == "on", "the blueprint did not load"

    @property
    def now(self):
        return int((dt_util.utcnow() - self.began).total_seconds())

    @property
    def messages(self):
        return list(self._messages)

    @property
    def texts(self):
        return [text for _, text in self._messages]

    async def _settle(self):
        # Not async_block_till_done: that would wait for the automation's own delays to end.
        for _ in range(40):
            await asyncio.sleep(0)
        for call in self.push.mock_calls[self._read :]:
            if call[2]["message"] == "clear_notification":
                self.cleared.append((self.now, call[2]["data"]["tag"]))
            else:
                self._messages.append((self.now, call[2]["message"]))
        self._read = len(self.push.mock_calls)

    async def until(self, second):
        """Move the clock forward to this second."""
        while self.now < second:
            self.freezer.tick(timedelta(seconds=STEP))
            async_fire_time_changed(self.hass)
            await self._settle()

    async def _set(self, entity, value, context=None):
        self.hass.states.async_set(entity, value, context=context or Context())
        await self._settle()

    async def schedule(self):
        await self._set(SCHEDULE, "on")

    async def answer(self, action):
        """Press a button of the latest question: YES, NO, IN_15 or IN_30."""
        ids = [
            button["action"]
            for call in self.push.mock_calls
            for button in call[2].get("data", {}).get("actions", [])
            if button["action"].startswith(action + "_")
        ]
        assert ids, f"no {action} button was sent"
        await self.press(ids[-1])

    async def press(self, action_id):
        """Fire a notification action with exactly this id."""
        self.hass.bus.async_fire("mobile_app_notification_action", {"action": action_id})
        await self._settle()

    async def by_hand(self, value):
        await self._set(SWITCH, value, Context(user_id="someone"))

    async def by_another_automation(self, value):
        await self._set(SWITCH, value, Context(parent_id="01ARZ3NDEKTSV4RRFFQ69G5FAV"))

    async def power(self, value):
        await self._set(POWER, value)

    async def stop(self):
        await self.hass.services.async_call(
            "automation", "turn_off", {"entity_id": "automation.coffee", "stop_actions": True}, blocking=True
        )


@pytest.fixture
async def coffee(hass, aioclient_mock, freezer, tmp_path):
    freezer.move_to("2026-01-05 06:00:00+00:00")
    hass.config.config_dir = str(tmp_path)
    folder = tmp_path / "blueprints" / "automation" / "test"
    folder.mkdir(parents=True)
    shutil.copy(BLUEPRINT, folder / "espresso.yaml")
    machine = Coffee(hass, aioclient_mock, freezer)
    yield machine
    if hass.states.get("automation.coffee"):
        await machine.stop()
