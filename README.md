# ☕ Coffee Machine Automation Blueprint

## Overview

This Home Assistant blueprint automates your coffee machine with a schedule helper, a smart switch and, if you like, heat-up detection based on power use.

## Features

- 🗓️ Schedule-based triggering
- 🔄 Optional start when you switch the machine on by hand
- ⚡ Time-based or wattage-based warm-up
- 🏡 Person presence check
- 📱 Mobile notifications with action buttons
- ⏱️ Configurable delays and messages

## Requirements

- Home Assistant **2024.10.0 or newer**
- A smart switch (an entity in the `switch` domain) that controls your coffee machine
- A `person` entity
- A phone or tablet with the Home Assistant companion app, with notifications allowed
- Wattage-based mode only: a power sensor (a `sensor` entity with device class `power`) that measures the coffee machine, for example from a power monitoring plug. Time-based mode does not need one; leave **Wattage Sensor** empty.

## Setup

### 1. Create the schedule helper

The schedule is the only helper you need. No number helpers are required.

1. Go to **Settings** > **Devices & services** > **Helpers**.
2. Select **Create helper** and choose **Schedule**.
3. Give it a name, for example `Coffee schedule`, and create it.
4. Open the schedule and add a block for each day and time you want coffee. The automation starts when a block **begins**; the end of a block does nothing, so a short block is enough.

If you set up an earlier version with helpers for the wattage readings, the blueprint no longer uses them. Delete them if nothing else does.

### 2. Import the blueprint

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Flasharor%2Fespresso-blueprint%2Fblob%2Fmain%2Fespresso.yaml)

Or go to **Settings** > **Automations & scenes** > **Blueprints**, select **Import blueprint** and paste:

```
https://github.com/lasharor/espresso-blueprint/blob/main/espresso.yaml
```

### 3. Create the automation

Create an automation from the blueprint, fill in the options below and save it.

## Configuration

| Option | Default | What it does |
| --- | --- | --- |
| **Coffee Machine Switch** | required | The switch the automation turns on and off. |
| **Person Home** | required | The automation only starts when this person is `home`. |
| **Notification Device** | required | The companion app device that gets the messages. |
| **Coffee Schedule** | required | The schedule helper from step 1. |
| **Enable Manual Trigger** | off | Also start when the switch is turned on by hand. |
| **Enable Manual Shutoff Detection** | off | Stop the run when the switch is turned off, whether the person is home or not. |
| **Warmup Mode** | Time-based | **Time-based** waits a fixed time. **Wattage-based** watches the power sensor. |
| **Warmup Delay** | 00:15:00 | Time-based mode: how long the machine warms up. |
| **Wattage Sensor** | empty | Wattage-based mode: the power sensor of the machine. Leave empty in time-based mode. |
| **Wattage Threshold** | 10 W | Wattage-based mode: below this the machine counts as no longer heating. |
| **Wattage Duration** | 5 minutes | Wattage-based mode: how long the power must stay below the threshold, without a break. |
| **First Notification Message** | Your coffee machine is warmed up and ready to brew! ☕ | Sent after the warm-up. |
| **Second Delay** | 00:15:00 | Time between the first and the second message. |
| **Second Notification Message** | Your coffee machine will turn off soon! Last chance for coffee! ☕📴 | The reminder before switching off. |
| **Final Delay** | 00:05:00 | Time between the reminder and switching off. |

## How it works

### Start

- **By schedule, machine already on:** no question is sent and the switch is not touched; the run goes straight to the warm-up. This way a machine that was switched on by hand, or left on, is still announced and switched off at the end of the run.
- **By schedule:** your phone asks "Do you want coffee? ☕" and the automation waits one minute for an answer. The buttons carry ids that belong to that question alone, so a button on another notification, or on an older question, is not taken as the answer. When the question is over (an answer, or no answer within the minute) it is removed from the phone. A new question replaces an older one that is still showing.

  | Answer | Result |
  | --- | --- |
  | **Yes** | The machine is switched on. |
  | No answer within a minute | The machine is switched on. |
  | **No** | The run stops. |
  | **In 15 minutes** / **In 30 minutes** | The automation waits that long, then switches the machine on if the selected person is still home. If they have left, the run stops and the machine stays off. |

- **By hand** (with **Enable Manual Trigger** on): turning the switch on yourself starts the warm-up straight away, without a question. Only a change from off to on counts: a switch coming back from `unavailable` or `unknown` (a plug reconnecting, a Home Assistant restart) and a switch-on made by an automation do not.

Both ways need the selected person to be home. Stopping a run with **Enable Manual Shutoff Detection** does not. A new start while a run is active begins the run again.

### Warm-up

- **Time-based:** waits for the **Warmup Delay**.
- **Wattage-based:** without a **Wattage Sensor** you get a warning, the machine is switched off and the run stops. Otherwise:
  1. If the power is already above the **Wattage Threshold**, the machine counts as heating and this step is skipped. Otherwise it waits up to 5 minutes for the power to rise above the threshold, which shows that the machine is heating.
  2. If it did, waits for the power to stay below the threshold for the **Wattage Duration**. After 45 minutes it stops waiting and carries on.
  3. If no rise was seen and the sensor reads `unavailable` or `unknown`, you get a warning, the machine is switched off and the run stops.
  4. If no rise was seen but the sensor works, it waits for the **Wattage Duration** and carries on.

### Finish

1. Sends the first message.
2. Waits for the **Second Delay** and sends the reminder.
3. Waits for the **Final Delay** and switches the machine off.

## Updating

To get a newer version, go to **Settings** > **Automations & scenes** > **Blueprints**, open the menu of this blueprint and select **Re-import blueprint**.

## Troubleshooting

The automation's **Traces** show which trigger started a run and where it stopped.

### Nothing happens at the scheduled time

- Check that the selected person's state is `home`.
- Check that the automation is enabled and that the schedule helper changes to `on` at the start of the block. A block that starts while the schedule is already `on` does not start a new run.

### The machine turns back on

- Re-import the blueprint (see [Updating](#updating)). Older versions could start again after switching the machine off.
- With **Enable Manual Trigger** on, anyone or anything that turns the switch from off to on starts a run, including the button on the plug. Turn the option off if you do not want that.
- Check the schedule for a second block, and the switch's history for another automation that turns it on.

### I switched the machine off, but messages still arrive

Turn on **Enable Manual Shutoff Detection**. It stops the run whether the selected person is home or not.

### Notifications are missing

- Check that notifications are allowed for the companion app on the phone.
- Under **Developer tools** > **Actions**, look for `notify.mobile_app_<device name>` and send a test message. The name comes from the name the app registered; renaming the device in Home Assistant does not change it.
- Two devices registered under the same name share one action. Give each a different name in the app.
- Check that **Notification Device** is the device you expect.
- To see the answer buttons, you may need to expand or long-press the notification.

### Wattage is never detected

- Check the sensor in **Developer tools** > **States**: it should show watts and change while the machine heats.
- Set the **Wattage Threshold** above the idle power of the machine and below its heating power.
- Keep the **Wattage Duration** shorter than the pause between heating pulses. A reading above the threshold starts the wait again. If the "ready" message only comes about 45 minutes after heating started, the power never stayed low long enough.
- A "ready" message about 5 minutes plus the **Wattage Duration** after switching on means no rise above the threshold was seen: lower the threshold, or check that the sensor belongs to the coffee machine and updates often enough.
- "Could not read the coffee machine power sensor" means the sensor was unavailable. Check the plug's connection.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the GNU General Public License v3.0 - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- Thanks to the Home Assistant community for inspiration and support
- Coffee lovers everywhere 🌍☕
