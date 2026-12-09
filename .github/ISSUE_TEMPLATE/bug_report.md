---
name: Bug report / unsupported drive
about: A drive is not detected, values look wrong, or something crashes
---

**Drive / adapter** (model, USB adapter or enclosure if any):

**What happens / what you expected:**

**Data source** (HDSentinel / own analysis) and **JSDriveProbe version** (Help → About):

**Attach (remove serial numbers if you like):**
- `sudo smartctl -x -j /dev/sdX`  (add `-d sat`, `-d sntrealtek`, … for USB adapters)
- the log from the window's log area, or the saved report (`.txt`)
