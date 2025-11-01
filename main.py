"""Keyboard & Mouse Macro Recorder

Hotkeys (global):
- F9  : Start/Stop recording
- F10 : Start playback (respects Loop checkbox)
- F11 : Stop playback

UI shows status and the recorded events. Uses pynput for global listeners and controllers.
"""

import threading
import time
import sys
import tkinter as tk
from tkinter import ttk, messagebox
from pynput import keyboard, mouse


class MacroRecorder:
    def __init__(self, ui_callback=None, status_callback=None):
        self.events = []  # list of (delta_time, event_dict)
        self.lock = threading.Lock()
        self.recording = False
        self.playing = False
        self.loop_playback = False
        self._last_time = None
        self.ui_callback = ui_callback
        self.status_callback = status_callback

        # Controllers for playback
        self.kb_controller = keyboard.Controller()
        self.mouse_controller = mouse.Controller()

        # Listeners
        self.kb_listener = keyboard.Listener(on_press=self._on_key_press, on_release=self._on_key_release)
        self.mouse_listener = mouse.Listener(on_click=self._on_click)

        # Global hotkeys for F9/F10/F11
        # Use GlobalHotKeys so the hotkey presses themselves are not recorded
        self.hotkeys = keyboard.GlobalHotKeys({
            '<f9>': self.toggle_record,
            '<f10>': self.start_playback_hotkey,
            '<f11>': self.stop_playback
        })

    def start(self):
        # Start listeners in background
        self.kb_listener.start()
        self.mouse_listener.start()
        self.hotkeys.start()

    def stop(self):
        self.kb_listener.stop()
        self.mouse_listener.stop()
        self.hotkeys.stop()

    def _record_event(self, ev):
        with self.lock:
            now = time.time()
            if self._last_time is None:
                delta = 0.0
            else:
                delta = now - self._last_time
            self._last_time = now
            self.events.append((delta, ev))
        if self.ui_callback:
            # send a copy to UI
            try:
                self.ui_callback(delta, ev)
            except Exception:
                pass

    # Pynput callbacks
    def _on_key_press(self, key):
        # Only record when in recording mode
        if not self.recording:
            return
        # Ignore our hotkeys
        try:
            name = key.char if hasattr(key, 'char') and key.char is not None else str(key)
        except Exception:
            name = str(key)
        if name.lower().endswith('f9') or name.lower().endswith('f10') or name.lower().endswith('f11'):
            return
        ev = {'type': 'key', 'action': 'press', 'key': self._format_key(key)}
        self._record_event(ev)

    def _on_key_release(self, key):
        if not self.recording:
            return
        try:
            name = key.char if hasattr(key, 'char') and key.char is not None else str(key)
        except Exception:
            name = str(key)
        if name.lower().endswith('f9') or name.lower().endswith('f10') or name.lower().endswith('f11'):
            return
        ev = {'type': 'key', 'action': 'release', 'key': self._format_key(key)}
        self._record_event(ev)

    def _on_click(self, x, y, button, pressed):
        if not self.recording:
            return
        ev = {'type': 'mouse', 'action': 'click', 'button': button.name, 'position': (x, y), 'pressed': pressed}
        self._record_event(ev)

    def _format_key(self, key):
        # Represent key as human-readable string
        if isinstance(key, keyboard.KeyCode):
            return key.char
        return str(key).split('.')[-1]

    # Recording control
    def start_recording(self):
        with self.lock:
            self.events = []
            self._last_time = None
            self.recording = True
        if self.status_callback:
            self.status_callback('recording')

    def stop_recording(self):
        with self.lock:
            self.recording = False
        if self.status_callback:
            self.status_callback('idle')

    def toggle_record(self):
        if self.recording:
            self.stop_recording()
        else:
            self.start_recording()

    # Playback
    def start_playback(self, loop=False):
        if self.playing:
            return
        if len(self.events) == 0:
            if self.status_callback:
                self.status_callback('idle')
            return
        self.playing = True
        self.loop_playback = loop
        self._stop_playback_flag = threading.Event()
        t = threading.Thread(target=self._playback_thread, daemon=True)
        t.start()
        if self.status_callback:
            self.status_callback('playing')

    def start_playback_hotkey(self):
        # Called by hotkey — start playback respecting loop setting if UI provided
        loop = getattr(self, 'ui_loop_pref', False)
        self.start_playback(loop=loop)

    def _playback_thread(self):
        try:
            while True:
                with self.lock:
                    local_events = list(self.events)
                for delta, ev in local_events:
                    if self._stop_playback_flag.is_set():
                        self.playing = False
                        if self.status_callback:
                            self.status_callback('idle')
                        return
                    time.sleep(delta)
                    if ev['type'] == 'key':
                        key = ev['key']
                        # try to map to Key if needed
                        self._do_key_event(ev['action'], key)
                    elif ev['type'] == 'mouse':
                        self._do_mouse_event(ev)
                if not self.loop_playback:
                    break
            self.playing = False
            if self.status_callback:
                self.status_callback('idle')
        except Exception as e:
            print('Playback error:', e)
            self.playing = False
            if self.status_callback:
                self.status_callback('idle')

    def _do_key_event(self, action, key_repr):
        # Map string to actual key where possible
        try:
            if len(key_repr) == 1:
                k = key_repr
            else:
                k = getattr(keyboard.Key, key_repr)
        except Exception:
            k = key_repr
        if action == 'press':
            try:
                self.kb_controller.press(k)
            except Exception:
                pass
        else:
            try:
                self.kb_controller.release(k)
            except Exception:
                pass

    def _do_mouse_event(self, ev):
        x, y = ev['position']
        btn = getattr(mouse.Button, ev['button']) if hasattr(mouse.Button, ev['button']) else mouse.Button.left
        # Move to position then press/release
        try:
            self.mouse_controller.position = (x, y)
            if ev['pressed']:
                self.mouse_controller.press(btn)
            else:
                self.mouse_controller.release(btn)
        except Exception:
            pass

    def stop_playback(self):
        if not getattr(self, '_stop_playback_flag', None):
            return
        self._stop_playback_flag.set()
        self.playing = False
        if self.status_callback:
            self.status_callback('idle')


class App:
    def __init__(self, root):
        self.root = root
        self.root.title('Macro Recorder')
        self.recorder = MacroRecorder(ui_callback=self._on_event_recorded, status_callback=self._set_status)
        self.recorder.start()
        self._build_ui()
        # wire UI preference to recorder
        self.recorder.ui_loop_pref = tk.BooleanVar(value=False)

    def _build_ui(self):
        frm = ttk.Frame(self.root, padding=10)
        frm.grid(sticky='nsew')
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        status_frame = ttk.Frame(frm)
        status_frame.grid(row=0, column=0, sticky='ew')
        ttk.Label(status_frame, text='Status:').grid(row=0, column=0, sticky='w')
        self.status_label = ttk.Label(status_frame, text='idle', foreground='gray')
        self.status_label.grid(row=0, column=1, sticky='w')

        controls = ttk.Frame(frm)
        controls.grid(row=1, column=0, sticky='ew', pady=(8, 8))
        self.loop_var = tk.BooleanVar(value=False)
        self.recorder.ui_loop_pref = self.loop_var
        ttk.Checkbutton(controls, text='Loop playback', variable=self.loop_var).grid(row=0, column=0, padx=4)
        ttk.Button(controls, text='Start Recording (F9)', command=self.recorder.start_recording).grid(row=0, column=1, padx=4)
        ttk.Button(controls, text='Stop Recording (F9)', command=self.recorder.stop_recording).grid(row=0, column=2, padx=4)
        ttk.Button(controls, text='Play (F10)', command=lambda: self.recorder.start_playback(loop=self.loop_var.get())).grid(row=0, column=3, padx=4)
        ttk.Button(controls, text='Stop (F11)', command=self.recorder.stop_playback).grid(row=0, column=4, padx=4)

        list_frame = ttk.LabelFrame(frm, text='Recorded actions')
        list_frame.grid(row=2, column=0, sticky='nsew')
        frm.rowconfigure(2, weight=1)
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        self.listbox = tk.Listbox(list_frame, height=15)
        self.listbox.grid(row=0, column=0, sticky='nsew')
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.listbox.yview)
        scrollbar.grid(row=0, column=1, sticky='ns')
        self.listbox.config(yscrollcommand=scrollbar.set)

        # Context menu for deleting actions
        self.list_menu = tk.Menu(self.root, tearoff=0)
        self.list_menu.add_command(label='Delete', command=self._delete_selected_actions)
        # Bind right-click (Button-3 on Windows) to show the context menu
        self.listbox.bind('<Button-3>', self._on_list_right_click)

        note = ttk.Label(frm, text='Hotkeys: F9 start/stop record, F10 play, F11 stop playback. Hotkeys are global.')
        note.grid(row=3, column=0, sticky='w', pady=(6, 0))

    def _on_event_recorded(self, delta, ev):
        # Called from recorder thread; schedule UI update in main thread
        self.root.after(0, lambda: self._append_list(delta, ev))

    def _append_list(self, delta, ev):
        # friendly string
        s = f"{delta:.3f}s - {ev['type']}"
        if ev['type'] == 'key':
            s += f" {ev['action']} '{ev['key']}'"
        elif ev['type'] == 'mouse':
            s += f" {ev['action']} {ev['button']} at {ev['position']} {'down' if ev['pressed'] else 'up'}"
        self.listbox.insert(tk.END, s)
        # auto-scroll
        self.listbox.yview_moveto(1)

    def _on_list_right_click(self, event):
        """Select the item under pointer and show context menu."""
        try:
            idx = self.listbox.nearest(event.y)
            # If nothing there, do nothing
            if idx is None:
                return
            # select the clicked item
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(idx)
            # popup menu
            self.list_menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                self.list_menu.grab_release()
            except Exception:
                pass

    def _delete_selected_actions(self):
        """Delete the selected actions from both the UI list and the recorder's events list."""
        sel = list(self.listbox.curselection())
        if not sel:
            return
        # Delete from highest index to lowest to keep indices valid
        sel_indices = sorted([int(i) for i in sel], reverse=True)
        with self.recorder.lock:
            for i in sel_indices:
                if 0 <= i < len(self.recorder.events):
                    del self.recorder.events[i]
        # Remove from listbox
        for i in sel_indices:
            try:
                self.listbox.delete(i)
            except Exception:
                pass

    def _set_status(self, status):
        # schedule in UI thread
        self.root.after(0, lambda: self._apply_status(status))

    def _apply_status(self, status):
        if status == 'recording':
            self.status_label.config(text='Recording...', foreground='red')
        elif status == 'playing':
            self.status_label.config(text='Playing...', foreground='green')
        else:
            self.status_label.config(text='idle', foreground='gray')


def main():
    root = tk.Tk()
    app = App(root)
    # Bind closing to stop listeners
    def on_close():
        if messagebox.askokcancel('Quit', 'Stop and quit?'):
            try:
                app.recorder.stop_playback()
                app.recorder.stop()
            except Exception:
                pass
            root.destroy()

    root.protocol('WM_DELETE_WINDOW', on_close)
    root.mainloop()


if __name__ == '__main__':
    main()
