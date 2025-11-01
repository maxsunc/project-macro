# Keyboard & Mouse Macro Recorder

Small cross-platform (works on Windows) keyboard and mouse macro recorder built with Python, tkinter and pynput.

Features
- Record keyboard presses/releases and mouse clicks (left/right/middle)
- Preserve timing between actions
- Playback recorded macro, with optional loop mode
- Global hotkeys: F9 = start/stop recording, F10 = play (respects loop checkbox), F11 = stop playback
- Simple tkinter UI showing status and recorded actions

Requirements
- Python 3.8+
- Windows: run PowerShell as Administrator if global hooks require elevated permissions

Install
Open PowerShell in this folder and run:

```powershell
python -m pip install -r requirements.txt
```

Run
```powershell
python main.py
```

Usage
- Press F9 to start recording. The UI will show "Recording..." and actions will populate the list.
- Press F9 again to stop recording.
- Check or uncheck "Loop playback" in the UI. Press F10 to start playback (it will loop when loop is checked).
- Press F11 to stop playback while looping.

Notes & Safety
- Depending on Windows security settings, raw input hooks may require elevated permissions for global capture.
- Hotkeys F9/F10/F11 are reserved by this app while it runs. Avoid conflicts with other global hotkeys.

Troubleshooting
- If hotkeys or hooks don't work, try running PowerShell as Administrator and re-run the app.

License
MIT
