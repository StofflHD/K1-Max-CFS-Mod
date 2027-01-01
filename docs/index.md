# K1 Max CFS Mod

An English setup guide for a **rooted Creality K1 Max with the official CFS upgrade**.
The installer brings adaptive KAMP, CFS controls in Fluidd, print-start
adjustments and Moonraker updates together in one SSH menu.

## Start here

| Your setup | Next step |
| --- | --- |
| Moonraker and Fluidd already work | [Install the CFS profile](install.md#existing-moonraker) with menu option **3**. |
| Fresh CFS firmware without a web stack | [Install Moonraker, Nginx and Fluidd](install.md#fresh-web-stack) with option **2**, then install the profile. |
| An earlier Helper Script or K1-Max-CFS setup is present | [Check existing files](install.md#existing-moonraker) before switching. |
| The mod is already installed | [Update through Moonraker](updates.md) or [restore the previous profile](recovery.md). |

## What changes during a print

The CFS firmware handles filament movement. The mod adds an empty-slot
check, runs adaptive mesh and purge, skips the first redundant tool change
and restores the nozzle target after later changes. [Read the print sequence](cfs.md).

## Before your first print

1. Confirm Klipper reports **Ready** and check the CFS slots in Fluidd.
2. Review the [OrcaSlicer profile](orca.md) and enable object labels.
3. Check that the selected slot is loaded and the toolhead is clear.
4. Supervise the first print. Stop if the tool, temperature or movement differs from the intended sequence.

!!! note "Verification"
    The installer passed offline tests. Live service startup, Moonraker updates
    and printing still need validation on the printer. See [sources and testing](sources.md).

[Installer repository](https://github.com/StofflHD/K1-Max-CFS-Mod/tree/k1-cfs)
