#!/usr/bin/env python3
"""
Background Music Player
Tabbed interface with Player and App Playlists.
Auto-save default & app-specific playlists, and auto-play mapped playlists when apps launch.
"""
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import ttk
import pygame
import keyboard
import os
import json
import threading
import time
import psutil
from pathlib import Path
import pystray
from PIL import Image, ImageDraw

class BackgroundMusicPlayer:
    def __init__(self):
        # Initialize audio mixer
        pygame.mixer.init()
        self.is_muted = False
        self.current_index = None
        self.current_app = None

        # Config file and saved playlists
        self.config_file = Path(__file__).with_name('config.json')
        self.default_playlist = []
        self.app_playlists = {}
        self.load_config()

        # Main window with tabs
        self.root = tk.Tk()
        self.root.title('Background Music Player')
        self.root.geometry('600x400')

        self.notebook = ttk.Notebook(self.root)
        self.player_frame = ttk.Frame(self.notebook)
        self.manager_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.player_frame, text='Player')
        self.notebook.add(self.manager_frame, text='App Playlists')
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # --- Player Tab ---
        self.listbox = tk.Listbox(self.player_frame)
        self.listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        controls = ttk.Frame(self.player_frame)
        controls.pack(fill=tk.X, padx=10)
        ttk.Button(controls, text='Add MP3', command=self.add_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(controls, text='Play', command=self.play).pack(side=tk.LEFT, padx=5)
        ttk.Button(controls, text='Pause/Unpause', command=self.toggle_play).pack(side=tk.LEFT, padx=5)
        ttk.Button(controls, text='Stop', command=self.stop).pack(side=tk.LEFT, padx=5)
        ttk.Button(controls, text='Save Default', command=self.save_default).pack(side=tk.LEFT, padx=5)

        options = ttk.Frame(self.player_frame)
        options.pack(fill=tk.X, padx=10, pady=5)
        self.shuffle_mode = False
        self.repeat_mode = False
        self.shuffle_btn = ttk.Button(options, text='Shuffle Off', command=self.toggle_shuffle)
        self.shuffle_btn.pack(side=tk.LEFT, padx=5)
        self.repeat_btn = ttk.Button(options, text='Repeat Off', command=self.toggle_repeat)
        self.repeat_btn.pack(side=tk.LEFT, padx=5)
        ttk.Label(options, text='Volume').pack(side=tk.LEFT, padx=5)
        self.volume_slider = ttk.Scale(options, from_=0, to=100, command=self.set_volume)
        self.volume_slider.set(70)
        self.volume_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        keyboard.add_hotkey('ctrl+alt+v', self.toggle_mute)

        # --- Manager Tab ---
        ttk.Label(self.manager_frame, text='Select App:').pack(anchor=tk.W, padx=10, pady=(10,0))
        self.app_var = tk.StringVar()
        self.app_combo = ttk.Combobox(self.manager_frame, textvariable=self.app_var, state='readonly')
        self.app_combo['values'] = list(self.app_playlists.keys())
        self.app_combo.pack(fill=tk.X, padx=10)
        ttk.Button(self.manager_frame, text='Browse...', command=self.browse_exe).pack(anchor=tk.E, padx=10, pady=(0,5))

        self.app_listbox = tk.Listbox(self.manager_frame)
        self.app_listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        mctrl = ttk.Frame(self.manager_frame)
        mctrl.pack(fill=tk.X, padx=10, pady=5)
        ttk.Button(mctrl, text='Add Songs', command=self.add_to_app).pack(side=tk.LEFT, padx=5)
        ttk.Button(mctrl, text='Remove Selected', command=self.remove_from_app).pack(side=tk.LEFT, padx=5)
        ttk.Button(mctrl, text='Delete Playlist', command=self.delete_app_playlist).pack(side=tk.LEFT, padx=5)

        self.app_combo.bind('<<ComboboxSelected>>', lambda e: self.load_app_playlist())

        # Populate initial playlist
        self.set_playlist(self.default_playlist)
        # Auto-play default first track if available
        if self.playlist:
            self.listbox.select_set(0)
            self.play()
        # Setup tray icon and background app watcher
        self.create_tray_icon()
        threading.Thread(target=self.watch_apps, daemon=True).start()
        # Handle window close event
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        # Start the GUI event loop
        self.root.mainloop()


    # Playlist management
    def set_playlist(self, paths):
        self.playlist = list(paths)
        self.listbox.delete(0, tk.END)
        for p in self.playlist:
            self.listbox.insert(tk.END, os.path.basename(p))

    def add_files(self):
        files = filedialog.askopenfilenames(filetypes=[('MP3 files','*.mp3')])
        for f in files:
            self.default_playlist.append(f)
        self.save_config()
        self.set_playlist(self.default_playlist)

    # Audio actions
    def play(self):
        # If nothing selected, auto-select first track
        sel = self.listbox.curselection()
        if not sel:
            if not self.playlist:
                return
            index = 0
            self.listbox.select_set(index)
        else:
            index = sel[0]
        path = self.playlist[index]
        pygame.mixer.music.load(path)
        pygame.mixer.music.play(loops=-1 if not self.repeat_mode else 0)
        self.current_index = index

    def toggle_play(self):
        if pygame.mixer.music.get_busy(): pygame.mixer.music.pause()
        else: pygame.mixer.music.unpause()

    def stop(self):
        pygame.mixer.music.stop()

    def toggle_mute(self):
        self.is_muted = not self.is_muted
        pygame.mixer.music.set_volume(0 if self.is_muted else float(self.volume_slider.get())/100)

    def toggle_shuffle(self):
        self.shuffle_mode = not self.shuffle_mode
        self.shuffle_btn.config(text=f'Shuffle {"On" if self.shuffle_mode else "Off"}')

    def toggle_repeat(self):
        self.repeat_mode = not self.repeat_mode
        self.repeat_btn.config(text=f'Repeat {"On" if self.repeat_mode else "Off"}')

    def set_volume(self, val):
        pygame.mixer.music.set_volume(float(val)/100)

    def on_close(self):
        pygame.mixer.quit()
        self.save_config()
        self.root.destroy()
    
    def on_closing(self):
        """Prompt to minimize to tray or quit application."""
        if messagebox.askyesno("Minimize to Tray", "Do you want to minimize to tray instead of quitting?"):
            self.minimize_to_tray()
        else:
            self.quit_application()

    # Config persistence
    def load_config(self):
        if self.config_file.exists():
            try:
                with open(self.config_file,'r') as f:
                    c=json.load(f)
                    self.default_playlist=c.get('default_playlist',[])
                    self.app_playlists=c.get('app_playlists',{})
            except:
                pass

    def save_config(self):
        try:
            with open(self.config_file,'w') as f:
                json.dump({'default_playlist':self.default_playlist,'app_playlists':self.app_playlists},f,indent=2)
        except:
            pass
    
    def save_default(self):
        """Save the current default playlist to config."""
        self.save_config()
        messagebox.showinfo('Saved', 'Default playlist saved.')

    # App-playlist mapping
    def browse_exe(self):
        exe = filedialog.askopenfilename(title='Select EXE', filetypes=[('EXE files','*.exe')])
        if not exe: return
        name = os.path.basename(exe)
        if name not in self.app_playlists: self.app_playlists[name]=[]
        self.app_combo['values']=list(self.app_playlists.keys())
        self.app_var.set(name)
        self.load_app_playlist()

    def load_app_playlist(self):
        name = self.app_var.get()
        paths = self.app_playlists.get(name,[])
        self.app_listbox.delete(0,tk.END)
        for p in paths: self.app_listbox.insert(tk.END, os.path.basename(p))

    def add_to_app(self):
        name = self.app_var.get()
        files = filedialog.askopenfilenames(filetypes=[('MP3 files','*.mp3')])
        for f in files: self.app_playlists[name].append(f)
        self.save_config(); self.load_app_playlist()

    def remove_from_app(self):
        name = self.app_var.get(); sel=self.app_listbox.curselection()
        for i in reversed(sel): del self.app_playlists[name][i]
        self.save_config(); self.load_app_playlist()

    def delete_app_playlist(self):
        name = self.app_var.get()
        if name in self.app_playlists:
            del self.app_playlists[name]
            self.save_config()
            self.app_combo['values']=list(self.app_playlists.keys())

    # Watch running apps and switch playlists
    def watch_apps(self):
        while True:
            running={p.info.get('name') for p in psutil.process_iter(['name']) if p.info.get('name')}
            select=None
            for exe in self.app_playlists:
                if exe in running:
                    select=exe; break
            if select and select!=self.current_app:
                self.current_app = select
                self.set_playlist(self.app_playlists[select])
                # auto-play first track for this app
                if self.playlist:
                    self.listbox.select_set(0)
                    self.play()
            elif not select and self.current_app:
                self.current_app = None
                self.set_playlist(self.default_playlist)
                # auto-play default first track
                if self.playlist:
                    self.listbox.select_set(0)
                    self.play()
            time.sleep(2)

    def create_tray_icon(self):
        # Create an icon image
        width = 64
        height = 64
        image = Image.new('RGB', (width, height), color='black')
        dc = ImageDraw.Draw(image)
        dc.rectangle((0, 0, width, height), fill='blue')
        # Define menu
        menu = pystray.Menu(
            pystray.MenuItem('Restore', self.restore_window),
            pystray.MenuItem('Quit', self.quit_application)
        )
        self.tray_icon = pystray.Icon('Background Music Player', image, 'Music Player', menu)
        self.tray_icon.visible = False

    def minimize_to_tray(self):
        self.root.withdraw()
        self.tray_icon.visible = True
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def restore_window(self, icon=None, item=None):
        self.tray_icon.visible = False
        self.root.deiconify()

    def quit_application(self, icon=None, item=None):
        self.tray_icon.stop()
        pygame.mixer.stop()
        pygame.mixer.quit()
        self.root.destroy()

if __name__=='__main__':
    BackgroundMusicPlayer()
