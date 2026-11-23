# Dashboard examples

These are standard Lovelace cards; no custom frontend resource is required. The IDs below are the default English entity IDs for a newly configured device. Home Assistant may choose another prefix when a charger name conflicts, and existing IDs may have been customized. Check **Settings → Devices & services → Entities** and replace IDs in the snippets before pasting.

## Main card

```yaml
type: entities
title: ElectroS EV Charger
show_header_toggle: false
entities:
  - entity: sensor.electros_ev_charger_charging_status
  - entity: sensor.electros_ev_charger_power
  - entity: sensor.electros_ev_charger_actual_current
  - entity: sensor.electros_ev_charger_grid_voltage
  - entity: sensor.electros_ev_charger_energy
  - entity: sensor.electros_ev_charger_energy_this_month
  - entity: sensor.electros_ev_charger_configured_current
```

## Detailed history

The statistics graph uses native Home Assistant long-term statistics for the live measurement entities. The history graph for device energy is a recorder state-history view, not a cumulative energy chart.

```yaml
type: vertical-stack
cards:
  - type: statistics-graph
    title: Charger power (last 7 days)
    days_to_show: 7
    chart_type: line
    period: hour
    stat_types:
      - mean
      - max
    entities:
      - sensor.electros_ev_charger_power
  - type: statistics-graph
    title: Grid voltage (last 7 days)
    days_to_show: 7
    chart_type: line
    period: hour
    stat_types:
      - mean
      - min
      - max
    entities:
      - sensor.electros_ev_charger_grid_voltage
  - type: history-graph
    title: Device energy counters (recent history)
    hours_to_show: 168
    entities:
      - sensor.electros_ev_charger_energy
      - sensor.electros_ev_charger_energy_this_month
```

Optional diagnostic sensors for maximum, minimum, and average grid/neutral voltage are disabled by default. Enable the needed sensors in the device's entity settings before adding them to a diagnostics card.

## Optional Energy Dashboard helpers

The session and monthly counters are not cumulative-total sensors and are not Energy Dashboard sources. For the charger in **Energy → Individual devices**, select its live **Power** sensor. Home Assistant can create an **Integral** helper from that kW sensor and add the resulting kWh energy sensor to the dashboard. If you want to configure it first, create an Integral helper in **Settings → Devices & services → Helpers**, then select that energy sensor as the individual device.

The Integral helper keeps its accumulated value across Home Assistant restarts, but the estimate integrates only samples Home Assistant received. It may miss energy during network disconnects or charger/network outages; persistence cannot reconstruct those gaps. If you need a daily/monthly split, a Utility Meter can consume this Integral sensor, but then use only one of those energy entities for this charger in Energy Dashboard. Do not add the Integral and its Utility Meter output as two separate device sources, or also add the device's session/month counters: those represent the same consumption and would double-count it. A power reading can be added as the dashboard's separate live power input; it is not an additional energy total.
