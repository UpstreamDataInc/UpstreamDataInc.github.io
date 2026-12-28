---
order: 4
---

# LoadSync(tm)

LoadSync(tm) is the building management software for your loadcenter. For hardware setup and UPS connections, see the [Loadcenter Guide](index.md#loadsynctm-setup).

LoadSync(tm) can be accessed remotely with the remote access web UI.  Please [contact us](contact.md) for the login.

## Access and permissions

LoadSync(tm) is an operator interface. Access to the controller allows settings and equipment controls to be changed. It does not provide separate per-person read-only accounts or per-user two-step sign-in. For users who only need to monitor equipment, use a [Fleet Manager Viewer account](#viewer-access).

Keep access limited to authorized operators. Contact support if you need to reset the remote-access login, for example when a member of your team leaves. Upstream support access is separate from your own Tailscale account. Contact support to review the remote support configuration on your unit.

## Navigation

The LoadSync(tm) interface uses a sidebar on the right side of the screen for navigating between pages.
The available pages depend on your loadcenter's hardware configuration.

<!-- pdf-checkboxes: static -->
!!! tip "Variable pages"

    LoadSync(tm) automatically selects which pages to display based on what type of unit you have.
    
    By default, the following pages will display:

    - [x] Overview
    - [x] Miners
    - [x] Graphs
    - [x] Alarms
    - [x] System

    Depending on what devices are communicating with LoadSync(tm), the follow pages may also appear:

    - [ ] Climate
    - [ ] Power
    - [ ] Engine
    - [ ] Market Sync

    !!! question "Missing pages/devices"
        
        If LoadSync(tm)  is having trouble communicating with a device, it may be missing some pages.
        Sometimes this can be rectified by running rediscovery, located on the `System` page under `Advanced`.
<!-- /pdf-checkboxes -->

## Overview

The overbiew page provides a quick overview of your loadcenter's status:

<div class="grid cards" markdown>

-   :lucide-layout-panel-left:{ .lg .middle } __Summary__

    ---

    - Fan status
    - Fan speed
    - Building temperature
    - Louver state
    - 3-phase amperage
    - Voltage
    
    *Hash Generator only*

    - RPM
    - Temperature
    - Oil Pressure
    - Gas Pressure
    - Battery Voltage


    ![Overview page](images/loadsync-home.png){ .fix-png }
    /// caption
    Summary tab
    ///
 

</div>

## Miners

The miners page displays a fleet overview of all discovered miners in a table with the following columns: 

- IP Address
- Hashrate
- Temperature
- Wattage
- Efficiency

![Miners fleet view](images/loadsync-miners.png){ .fix-png width="50%" }
/// caption
Miners page
///

### Scanning for Miners

To discover miners on the network, click the **Re-Scan Miners** button at the top of the page. LoadSync(tm) will scan the local network and populate the table with any miners it finds. Miners can obtain IP addresses automatically from DHCP; fixed addresses are not required. Keep LoadSync(tm) and the miners on the same local subnet.

!!! note
    LoadSync(tm) automatically searches for miners on startup, so this may not even be required unless there are miners missing from the list.

### Miner Watchdog

The Watchdog monitors individual miners for low hashrate. Open the **Watchdog** tab on the **Miners** page to configure it. It is off by default so installing an update does not unexpectedly enable automatic miner restarts.

The settings below are for LoadSync 0.9.1.

| Setting | Description | Default |
| --- | --- | --- |
| Watchdog Enabled | Enable monitoring for degraded miners. | Off |
| Alarm Only | Raise an alarm instead of automatically rebooting a degraded miner. Available in LoadSync 0.9.0 and later. | Off |
| Hashrate Threshold | Fraction of the miner's expected hashrate below which it is considered degraded. | 50% |
| Min. Uptime | Minimum software uptime reported by the miner before it is eligible. | 4 hours |
| Max Reboots | Maximum reboot attempts per miner before it is flagged for repair. | 3 |
| Reboot Cooldown | Time to wait after a successful reboot before another attempt on the same miner. | 24 hours |

The threshold is relative to the miner's expected hashrate available to LoadSync, not its previous peak rate. For example, a miner with an expected hashrate of 100 TH/s is degraded below 50 TH/s at a 50% threshold, or below 90 TH/s at a 90% threshold. A 5% reduction from the expected hashrate would not meet either threshold.

In Alarm Only mode, the Watchdog does not reboot miners. In automatic mode, it attempts to restart eligible miners and raises an alarm for persistently degraded miners that have exhausted their attempts or cannot be restarted. A failed attempt also counts toward the limit and is retried only after a short delay. The tracked attempts reset when the LoadSync application restarts. A new degraded-miner alarm has a 10-minute hold-off.

!!! tip "Choosing a mode"
    Use Alarm Only if you want to investigate smaller performance losses manually, such as when using a 90% threshold. Automatic restarts are more appropriate for substantial underperformance, such as below the default 50% threshold. Select a threshold that accounts for intentional tuning and operating conditions.

The Watchdog is designed to operate alongside Auto Balance and other load controls. It skips miners that report they are not mining, have insufficient uptime, or do not report enough data to compare actual and expected hashrate. Automatic reboots are deferred during active load-changing operations or Sleep Mode. The Min. Uptime setting gives miners time to resume hashing after power is restored. The Watchdog does not override [PDU port locks](#port-locks-and-manual-control).

### Individual Miner Controls

!!! tip "Miner Details"
    Clicking on a miner's IP address in the fleet table opens a detailed view with the tabs described below.

=== "Basic"

    Displays real-time miner metrics:

    <div class="grid cards" markdown>

    -   :lucide-hash:{ .lg .middle } __Hashrate__

        ---

        Current mining speed

    -   :lucide-thermometer:{ .lg .middle } __Board Temperatures__

        ---

        Temperature readings per hashboard

    -   :lucide-zap:{ .lg .middle } __Wattage__

        ---

        Current power consumption

    -   :lucide-gauge:{ .lg .middle } __Efficiency__

        ---

        Watts per terahash (W/TH)

    -   :lucide-clock:{ .lg .middle } __Uptime__

        ---

        Time since last restart

    </div>

    ![Miner detail - Basic tab](images/loadsync-miner-basic.png){ .fix-png width="50%" }
    /// caption
    Miner basic tab
    ///
    
=== "Settings"

    Provides controls for the miner:

    <div class="grid cards" markdown>

    -   :lucide-zap:{ .lg .middle } __Power Limit__

        ---

        Adjust the wattage limit

    -   :lucide-power:{ .lg .middle } __Enable/Disable Mining__

        ---

        Toggle mining on or off

    -   :lucide-lightbulb:{ .lg .middle } __Fault Light__

        ---

        Toggle the miner's fault indicator LED

    -   :lucide-refresh-cw:{ .lg .middle } __Reboot__

        ---

        Restart the miner

    </div>

    ![Miner detail - Settings tab](images/loadsync-miner-settings.png){ .fix-png width="50%" }
    /// caption
    Miner settings tab
    ///
    
=== "Advanced"

    Shows additional diagnostic data for the miner.

### Power limits and power modes

The wattage shown on the **Basic** tab is the miner's reported consumption. The wattage limit on the **Settings** tab is a configured target, not a measurement.

If the miner does not report a numeric power target, the limit may display as `???W`. For example, some WhatsMiner firmware reports a Low or High power mode instead of a numeric limit. This does not mean the miner is drawing zero watts or that a previously applied setting failed. Fleet Manager may display a [default value](#miner-power-limits) in this case.

Power modes and numeric power limits are separate firmware settings. A successfully applied numeric power limit on supported WhatsMiner stock firmware persists across a miner reboot or loss of power. Depending on firmware and LoadSync version, setting a numeric limit may return the miner to Normal mode. Changing tuning settings can temporarily interrupt mining. Verify the reported power limit and actual consumption after the miner settles. Contact support if the limit remains unknown.

### Miner firmware

Stock manufacturer firmware is recommended for WhatsMiner devices. Mixed compatible stock firmware versions can operate together; stable miners do not need to be updated solely to match the rest of the fleet. If a miner has problems, check for a manufacturer-supported update for its exact model and control board. Do not assume aftermarket firmware or automatic bulk firmware updates are supported.

## Climate

The climate page monitors and controls the loadcenter's ventilation system. It is organized into tabs:

=== "Basic"

    Displays current climate readings:

    <div class="grid cards" markdown>

    -   :lucide-power:{ .lg .middle } __Fan Status__

        ---

        Whether the fan system is running

    -   :lucide-gauge:{ .lg .middle } __Fan Speed__

        ---

        Current speed as a percentage (0–100%)

    -   :lucide-thermometer:{ .lg .middle } __Building Temperature__

        ---

        Current internal temperature

    -   :lucide-droplets:{ .lg .middle } __Building Humidity__

        ---

        Current internal humidity

    -   :lucide-blinds:{ .lg .middle } __Louver State__

        ---

        Whether the building louvers are open or closed

    </div>

    ![Climate - Basic tab](images/loadsync-climate-basic.png){ .fix-png width="50%" }
    /// caption
    Climate basic tab
    ///
    
=== "Settings"

    Provides controls for the fan system:

    <div class="grid cards" markdown>

    -   :lucide-power:{ .lg .middle } __Fan Enabled__

        ---

        Turn the fan system on or off

    -   :lucide-bot:{ .lg .middle } __Fan Auto__

        ---

        Toggle automatic temperature-based fan control

    -   :lucide-gauge:{ .lg .middle } __Min. Speed__

        ---

        Set the minimum fan speed (0–100%)

    -   :lucide-thermometer:{ .lg .middle } __Target Temp.__

        ---

        Set the target temperature for auto mode

    </div>

    !!! tip "Auto Mode Behavior"
        When auto mode is enabled, the fans will automatically adjust speed to maintain the target temperature. When disabled, fans run at the minimum speed setting.

    ![Climate - Settings tab](images/loadsync-climate-settings.png){ .fix-png width="50%" }
    /// caption
    Climate settings tab
    ///
    
## Power

The power page monitors the loadcenter's power distribution units (PDUs) and electrical output.

=== "Basic"

    Displays per-phase power data:

    <div class="grid cards" markdown>

    -   :lucide-activity:{ .lg .middle } __Amperage__

        ---

        Current draw per phase

    -   :lucide-zap:{ .lg .middle } __Voltage__

        ---

        Voltage per phase

    -   :lucide-bolt:{ .lg .middle } __Kilowatts__

        ---

        Power output per phase

    </div>

    ![Power - Basic tab](images/loadsync-power-basic.png){ .fix-png width="50%" }
    /// caption
    Power basic tab
    ///
    
=== "PDUs"

    Lists all connected PDUs with their status.

    !!! tip "PDU Details"
        Clicking on an individual PDU shows detailed port-level information including per-phase amperage, voltage, and kilowatt readings.

    ![Power - PDU list](images/loadsync-power-pdus.png){ .fix-png width="50%" }
    /// caption
    PDU list
    ///
    
    ![Individual PDU detail](images/loadsync-pdu-detail.png){ .fix-png width="50%" }
    /// caption
    PDU details
    ///
    
### Port locks and manual control

LoadSync(tm) tracks reasons a port must remain off. A port held off by an automation cannot be energized by a conflicting manual command. A manual off command, when permitted, adds its own hold; releasing an automatic hold does not remove a manual hold.

In LoadSync 0.9.1, manual PDU switching is unavailable while Auto Balance is enabled. It is also restricted during certain other operations, including port mapping. If a command is blocked, check the port status and the active control mode rather than assuming the command was queued. Do not disable Auto Balance just to override a lock.

## Engine

!!! info
    The engine page is only available on loadcenters equipped with an engine/generator.

The engine page monitors and controls the loadcenter's generator. It is organized into tabs:

=== "Basic"

    Displays real-time engine metrics:

    <div class="grid cards" markdown>

    -   :lucide-gauge:{ .lg .middle } __RPM__

        ---

        Current engine speed

    -   :lucide-thermometer:{ .lg .middle } __Temperature__

        ---

        Engine temperature

    -   :lucide-droplet:{ .lg .middle } __Oil Pressure__

        ---

        Current oil pressure

    -   :lucide-flame:{ .lg .middle } __Gas Pressure__

        ---

        Current gas pressure

    -   :lucide-battery:{ .lg .middle } __Battery Voltage__

        ---

        Engine battery voltage

    -   :lucide-zap:{ .lg .middle } __Phase Data__

        ---

        Per-phase voltage, amperage, and kilowatt output

    </div>

    ![Engine - Basic tab](images/loadsync-engine-basic.png){ .fix-png width="50%" }
    /// caption
    Engine basic tab
    ///
    
=== "Settings"

    Provides engine controls:

    <div class="grid cards" markdown>

    -   :lucide-octagon:{ .lg .middle } __ESD (Emergency Shutdown)__

        ---

        Opens a confirmation dialog to shut down the engine

    -   :lucide-flame:{ .lg .middle } __Minimum Gas Pressure Alert__

        ---

        Set the threshold for low gas pressure alarms

    -   :lucide-thermometer:{ .lg .middle } __High Temp. Alert__

        ---

        Set the threshold for high temperature alarms

    -   :lucide-scale:{ .lg .middle } __Auto Balance__

        ---

        When enabled, automatically manages miner load based on engine operating conditions and power limits. Auto Balance can shed load in response to low RPM, low gas pressure, high temperature or a power limit, then restore load as conditions permit.

    </div>

    ![Engine - Settings tab](images/loadsync-engine-settings.png){ .fix-png width="50%" }
    /// caption
    Engine settings tab
    ///
    
    !!! danger "Emergency Shutdown"
        The ESD button will immediately shut down the engine. You will be prompted to confirm before the shutdown is executed.

## Graphs

The graphs page displays historical data charts for your loadcenter's systems. The available graph categories depend on your hardware configuration and may include **Engine**, **Power**, and **Climate**.

!!! tip "Chart timeframes"
    Each chart supports multiple timeframe selections:

    - 1 hour
    - 6 hours
    - 1 day
    - 1 week
    - 1 month

![Graphs page](images/loadsync-graphs.png){ .fix-png width="50%" }
/// caption
Graphs page
///

### Engine Graphs

Displays historical charts for RPM, temperature, oil pressure, gas pressure, battery voltage, and per-phase amperage. Alarm events are highlighted on the charts as colored overlays.

### Power Graphs

Displays historical charts for PDU amperage, voltage, and kilowatt readings. High-amperage alarm events are highlighted on the charts.

### Climate Graphs

Displays historical charts for fan speed, building temperature, and building humidity.

## Alarms

The alarms page tracks system alerts and is organized into tabs:

=== "Basic"

    Shows all currently active alarms with descriptions and icons.

=== "History"

    Shows a log of past alarms with timestamps, allowing you to review when issues occurred.

    ![Alarms - History tab](images/loadsync-alarms-history.png){ .fix-png width="50%" }
    /// caption
    Alarm history tab
    ///
    
=== "Callouts"

    Configures external alarm notifications via [ntfy.sh](https://ntfy.sh). When enabled, alarm events will be pushed as notifications to your device.

Alarm types include:

- **Engine alarms** — RPM, temperature, oil pressure, battery voltage, gas pressure
- **Power alarms** — High amperage on PDUs

## Market Sync

!!! info
    Market Sync is only available on loadcenters connected to the ERCOT power grid.

Market Sync allows LoadSync(tm) to automatically respond to real-time electricity pricing from ERCOT (Electric Reliability Council of Texas). When the price exceeds your configured limit, LoadSync(tm) will automatically pause mining operations and resume them when prices drop back down.

=== "Basic"

    Displays the current market price and sync status.

    ![Market Sync - Basic tab](images/loadsync-sync-basic.png){ .fix-png width="50%" }
    /// caption
    Market sync basic tab
    ///
    
=== "Settings"

    Provides configuration options:

    <div class="grid cards" markdown>

    -   :lucide-dollar-sign:{ .lg .middle } __Price Limit__

        ---

        Set the price threshold (in $/MWh) at which mining should be paused

    -   :lucide-timer:{ .lg .middle } __Sleep Time__

        ---

        Duration (in seconds) to maintain the current state after a price change; set to 0 to disable

    -   :lucide-scale:{ .lg .middle } __Auto Balance__

        ---

        Enable or disable automatic market sync response

    -   :lucide-map-pin:{ .lg .middle } __Region__

        ---

        Select your ERCOT pricing region from the dropdown

    </div>

    Available ERCOT regions:

    | Hub Regions   | Load Zone Regions |
    |---------------|-------------------|
    | HB_BUSAVG     | LZ_AEN            |
    | HB_HOUSTON    | LZ_CPS            |
    | HB_HUBAVG     | LZ_HOUSTON        |
    | HB_NORTH      | LZ_LCRA           |
    | HB_PAN        | LZ_NORTH          |
    | HB_SOUTH      | LZ_RAYBN          |
    | HB_WEST       | LZ_SOUTH          |
    |               | LZ_WEST           |

    ![Market Sync - Settings tab](images/loadsync-sync-settings.png){ .fix-png width="50%" }
    /// caption
    Market sync settings tab
    ///
    
## System

The system page provides network information and setup tools, organized into tabs:

=== "Network"

    Displays the loadcenter's current network configuration including IP address and connection details.

=== "Tailscale"

    Provides Tailscale VPN setup with a scannable QR code for quick authentication.

    !!! tip "Full Setup Guide"
        See [Tailscale Remote Access](#tailscale-remote-access) below for a detailed walkthrough.

## Tailscale Remote Access

Tailscale allows for secure, remote access to any miners on a LoadSync(tm) accessible subnet.

### Prerequisites

1. Visit [tailscale.com/docs/install](https://tailscale.com/docs/install) to download and install the Tailscale client on your computer or mobile device.
2. Sign up for a Tailscale account if you don't have one.

### Setup

!!! tip "Connecting Tailscale"
    1. On the LoadSync interface, navigate to the **System Page** and select the **Tailscale** tab.
    2. If you do not see a Login QR code, click the **New Login** button to generate one.
    3. Scan the QR code with your smartphone and log in using your Tailscale account.
    4. Once authenticated, press the **Connect** button on your smartphone device.

### Verification

After connecting, the **Tailscale State** should display as "Running" and your account email will appear in the **Profile** dropdown.

You may need to enable the routes on the Tailscale web admin panel.
To enable them, click the `...` dropdown next to a unit, select `Edit route settings...`, and ensure the route is enabled under `Subnet routes`.

!!! info "More Information"
    For a detailed walkthrough, see the [Tailscale Quickstart Guide](https://tailscale.com/docs/how-to/quickstart).

### Multiple sites

Use a different, non-overlapping LAN subnet at each site. Also avoid overlap with the local network from which you connect. Fleet Manager does not remove this requirement for direct access through Tailscale. See [Network connection](index.md#network-connection) for router setup.

Tailscale access is controlled by your tailnet and its route and access policies. Being able to reach the site from your office does not imply that equipment at the site can initiate connections back to the office. Check that the intended direction is allowed before configuring remote services.

## LoadSync API

For custom monitoring dashboards, open `/docs` on your authorized LoadSync instance to view the interactive API documentation. The OpenAPI schema is available at `/openapi.json`. Use the documented telemetry and status endpoints for monitoring.

!!! warning "API access"
    The controller API also exposes equipment control and settings changes. Not all GET endpoints are read-only. A dashboard that only calls telemetry endpoints is not the same as an enforced read-only account. Use Fleet Manager's Viewer role when access must be restricted to monitoring.

## Fleet Manager

Fleet Manager provides remote monitoring and management of LoadSync devices. Contact support to arrange access.

### Viewer access

The Viewer role allows users to monitor sites and devices in their organization without permission to send hardware commands, change settings, or create, edit or delete sites. Site management requires the appropriate permissions. Older versions may display controls that the Viewer role cannot use.

### Miner power limits

If a miner does not report a numeric power target, Fleet Manager can display a default of 3.60 kW. This is a display fallback, not the configured limit or the actual power consumption. Compare the configured limit reported by the miner with its measured wattage. See [Power limits and power modes](#power-limits-and-power-modes).

### Site history

Historical telemetry belongs to the device, not the site name. Deleting a site does not delete the recorded device telemetry, but it unassigns the devices. A new site, even with the same name, is a separate site. When the same devices are reassigned, their retained history can be included in the new site. Previous assignments, device names and power ratings are not automatically restored. Contact support before deleting a site if you need to preserve continuity.

### Alarms and data gaps

Fleet Manager records alarms from incoming device telemetry. A gap in reporting is not a zero measurement or proof that no alarms occurred. Alarms raised and cleared while a device is not reporting may not appear in the history.

The **Balanced** status indicates phase balance; it is not itself an alarm notification. Engine and power graphs and alarm history help identify changes in load, but do not provide a complete record of when Auto Balance shed load or why. A drop in the graph alone does not establish the cause.
