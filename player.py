import os
import math
import random
import subprocess
import sys
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gst', '1.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Gst
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC

Gst.init(None)

class MiniPlayer(Gtk.Window):
    def __init__(self):
        super().__init__(title="PlayerL")
        
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_default_size(290, 58)
        self.set_resizable(False)
        
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)
        self.set_app_paintable(True)

        self.connect("draw", self.on_draw)

        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self.on_drag)

        self.player = Gst.ElementFactory.make("playbin", "player")
        self.playlist = []
        self.shuffled_playlist = []
        self.current_index = 0
        self.is_playing = False
        self.is_seeking = False

        self.play_mode = 0 
        self.mode_tooltips = ["🔁 Normal", "🔁 Repetir Todo", "🔂 Repetir Una", "🔀 Aleatorio"]

        self.bg_rgb = (30 / 255.0, 144 / 255.0, 255 / 255.0)
        self.bg_alpha = 0.92

        self.build_ui()
        self.load_css()
        
        GLib.timeout_add(500, self.update_progress)

    def on_draw(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        radius = height / 2.0

        cr.save()
        cr.set_operator(0)
        cr.paint()
        cr.restore()

        cr.new_sub_path()
        cr.arc(width - radius, radius, radius, -math.pi / 2, math.pi / 2)
        cr.arc(radius, radius, radius, math.pi / 2, 3 * math.pi / 2)
        cr.close_path()

        r, g, b = self.bg_rgb
        cr.set_source_rgba(r, g, b, self.bg_alpha)
        cr.fill_preserve()

        cr.set_source_rgba(1.0, 1.0, 1.0, 0.3)
        cr.set_line_width(1.2)
        cr.stroke()

        return False

    def load_css(self):
        css_provider = Gtk.CssProvider()
        css_data = """
        window, box {
            background-color: transparent;
        }
        .titulo { color: #ffffff; font-weight: bold; font-size: 10px; }
        .artista { color: rgba(255, 255, 255, 0.85); font-size: 8.5px; }
        .tiempo { color: rgba(255, 255, 255, 0.8); font-size: 8.5px; }
        button {
            background: rgba(0, 0, 0, 0.22);
            border: none;
            color: #ffffff;
            border-radius: 10px;
            padding: 1px 5px;
            font-size: 9.5px;
        }
        button:hover { background-color: rgba(0, 0, 0, 0.42); }
        button.cerrar:hover { background-color: rgba(235, 64, 52, 0.85); }
        scale trough { min-height: 2.5px; border-radius: 1.25px; background-color: rgba(0, 0, 0, 0.28); }
        scale highlight { background-color: #ffffff; border-radius: 1.25px; }
        scale slider { min-width: 7px; min-height: 7px; border-radius: 50%; background-color: #ffffff; }
        
        .menu-capsula {
            background-color: rgba(24, 24, 28, 0.94);
            border-radius: 16px;
            border: 1px solid rgba(255, 255, 255, 0.2);
            padding: 3px 6px;
        }
        .menu-capsula button {
            background: transparent;
            color: #ffffff;
            padding: 3px 8px;
            border-radius: 10px;
            font-size: 9px;
        }
        .menu-capsula button:hover {
            background-color: rgba(255, 255, 255, 0.15);
        }
        """
        css_provider.load_from_data(css_data.encode())
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def build_ui(self):
        self.overlay = Gtk.Overlay()
        self.add(self.overlay)

        main_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        main_box.set_margin_top(4)
        main_box.set_margin_bottom(4)
        main_box.set_margin_start(12)
        main_box.set_margin_end(12)
        self.overlay.add(main_box)

        self.cover_image = Gtk.Image()
        self.set_default_cover()
        main_box.pack_start(self.cover_image, False, False, 0)

        right_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        main_box.pack_start(right_box, True, True, 0)

        top_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        
        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.lbl_title = Gtk.Label(label="Sin canción")
        self.lbl_title.set_xalign(0)
        self.lbl_title.set_ellipsize(3)
        self.lbl_title.get_style_context().add_class("titulo")

        self.lbl_artist = Gtk.Label(label="Abre música 📁")
        self.lbl_artist.set_xalign(0)
        self.lbl_artist.set_ellipsize(3)
        self.lbl_artist.get_style_context().add_class("artista")

        info_box.pack_start(self.lbl_title, False, False, 0)
        info_box.pack_start(self.lbl_artist, False, False, 0)
        top_box.pack_start(info_box, True, True, 0)

        self.btn_open = Gtk.Button(label="📁")
        self.btn_open.set_tooltip_text("Opciones de apertura")
        self.btn_open.connect("clicked", self.on_open_clicked)
        top_box.pack_start(self.btn_open, False, False, 0)

        btn_close = Gtk.Button(label="✕")
        btn_close.get_style_context().add_class("cerrar")
        btn_close.connect("clicked", Gtk.main_quit)
        top_box.pack_start(btn_close, False, False, 0)

        right_box.pack_start(top_box, False, False, 0)

        prog_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.lbl_current = Gtk.Label(label="0:00")
        self.lbl_current.get_style_context().add_class("tiempo")

        self.slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.slider.set_draw_value(False)
        self.slider.connect("button-press-event", lambda w, e: setattr(self, 'is_seeking', True))
        self.slider.connect("button-release-event", self.on_seek_release)

        self.lbl_total = Gtk.Label(label="0:00")
        self.lbl_total.get_style_context().add_class("tiempo")

        prog_box.pack_start(self.lbl_current, False, False, 0)
        prog_box.pack_start(self.slider, True, True, 0)
        prog_box.pack_start(self.lbl_total, False, False, 0)
        right_box.pack_start(prog_box, False, False, 0)

        ctrl_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        ctrl_box.set_halign(Gtk.Align.CENTER)

        self.btn_mode = Gtk.Button(label="🔁")
        self.btn_mode.set_tooltip_text(self.mode_tooltips[0])
        self.btn_mode.connect("clicked", self.on_toggle_mode)

        btn_prev = Gtk.Button(label="⏮")
        btn_prev.connect("clicked", self.on_prev)

        self.btn_play = Gtk.Button(label="▶")
        self.btn_play.connect("clicked", self.on_play_pause)

        btn_next = Gtk.Button(label="⏭")
        btn_next.connect("clicked", self.on_next)

        ctrl_box.pack_start(self.btn_mode, False, False, 0)
        ctrl_box.pack_start(btn_prev, False, False, 0)
        ctrl_box.pack_start(self.btn_play, False, False, 0)
        ctrl_box.pack_start(btn_next, False, False, 0)
        right_box.pack_start(ctrl_box, False, False, 0)

        self.create_floating_menu()

    def create_floating_menu(self):
        self.menu_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.menu_box.get_style_context().add_class("menu-capsula")
        self.menu_box.set_halign(Gtk.Align.END)
        self.menu_box.set_valign(Gtk.Align.START)
        self.menu_box.set_margin_top(2)
        self.menu_box.set_margin_end(45)

        btn_folder = Gtk.Button(label="📁 Carpeta")
        btn_folder.connect("clicked", self.open_folder_mode)
        self.menu_box.pack_start(btn_folder, False, False, 0)

        btn_files = Gtk.Button(label="🎵 Canciones")
        btn_files.connect("clicked", self.open_files_mode)
        self.menu_box.pack_start(btn_files, False, False, 0)

        btn_dismiss = Gtk.Button(label="✕")
        btn_dismiss.connect("clicked", lambda w: self.menu_box.hide())
        self.menu_box.pack_start(btn_dismiss, False, False, 0)

        self.menu_box.no_show_all = True
        self.menu_box.hide()
        
        self.overlay.add_overlay(self.menu_box)

    def on_open_clicked(self, widget):
        if self.menu_box.get_visible():
            self.menu_box.hide()
        else:
            self.menu_box.show_all()

    def set_default_cover(self):
        icon_theme = Gtk.IconTheme.get_default()
        pixbuf = icon_theme.load_icon("audio-x-generic", 42, 0)
        self.cover_image.set_from_pixbuf(pixbuf)
        self.bg_rgb = (30 / 255.0, 144 / 255.0, 255 / 255.0)
        self.queue_draw()

    def extract_dominant_color(self, pixbuf):
        width = pixbuf.get_width()
        height = pixbuf.get_height()
        rowstride = pixbuf.get_rowstride()
        n_channels = pixbuf.get_n_channels()
        pixels = pixbuf.get_pixels()
        
        r_total, g_total, b_total, count = 0, 0, 0, 0
        step = max(1, width // 12)
        
        for y in range(0, height, step):
            for x in range(0, width, step):
                idx = y * rowstride + x * n_channels
                if idx + 2 < len(pixels):
                    r_total += pixels[idx]
                    g_total += pixels[idx+1]
                    b_total += pixels[idx+2]
                    count += 1
                    
        if count > 0:
            return (
                (r_total // count) / 255.0,
                (g_total // count) / 255.0,
                (b_total // count) / 255.0
            )
        return (30 / 255.0, 144 / 255.0, 255 / 255.0)

    def extract_metadata(self, filepath):
        title = os.path.basename(filepath)[:-4]
        artist = "Artista desconocido"
        cover_loaded = False

        try:
            audio = MP3(filepath, ID3=ID3)
            if audio.tags:
                if "TIT2" in audio.tags:
                    title = str(audio.tags["TIT2"])
                if "TPE1" in audio.tags:
                    artist = str(audio.tags["TPE1"])
                
                for tag in audio.tags.values():
                    if isinstance(tag, APIC):
                        loader = GdkPixbuf.PixbufLoader()
                        loader.write(tag.data)
                        loader.close()
                        pixbuf = loader.get_pixbuf()
                        
                        self.bg_rgb = self.extract_dominant_color(pixbuf)
                        self.queue_draw()
                        
                        scaled_pixbuf = pixbuf.scale_simple(42, 42, GdkPixbuf.InterpType.BILINEAR)
                        self.cover_image.set_from_pixbuf(scaled_pixbuf)
                        cover_loaded = True
                        break
        except Exception as e:
            print(f"Error leyendo metadatos: {e}")

        self.lbl_title.set_text(title)
        self.lbl_artist.set_text(artist)
        if not cover_loaded:
            self.set_default_cover()

    def load_track(self, index):
        active_list = self.shuffled_playlist if self.play_mode == 3 and self.shuffled_playlist else self.playlist
        if not active_list:
            return
        
        self.current_index = index % len(active_list)
        filepath = active_list[self.current_index]
        
        if not os.path.exists(filepath):
            return

        self.player.set_state(Gst.State.NULL)
        
        # Conversión segura de ruta a URI compatible con GStreamer
        file_uri = GLib.filename_to_uri(os.path.abspath(filepath))
        self.player.set_property("uri", file_uri)
        
        self.extract_metadata(filepath)
        
        self.player.set_state(Gst.State.PLAYING)
        self.is_playing = True
        self.btn_play.set_label("⏸")

    def get_system_music_folder(self):
        try:
            result = subprocess.run(['xdg-user-dir', 'MUSIC'], stdout=subprocess.PIPE, text=True)
            path = result.stdout.strip()
            if path and os.path.exists(path):
                return path
        except Exception:
            pass
        
        home = os.path.expanduser("~")
        for folder in ["Música", "Music", "musica"]:
            full_path = os.path.join(home, folder)
            if os.path.exists(full_path):
                return full_path
        return home

    def open_folder_mode(self, widget):
        self.menu_box.hide()
        dialog = Gtk.FileChooserDialog(
            title="Seleccionar carpeta de música",
            parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER
        )
        dialog.set_current_folder(self.get_system_music_folder())
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, "Abrir", Gtk.ResponseType.OK)
        
        if dialog.run() == Gtk.ResponseType.OK:
            folder = dialog.get_filename()
            if folder and os.path.isdir(folder):
                self.playlist = sorted([
                    os.path.join(folder, f) for f in os.listdir(folder) 
                    if f.lower().endswith(".mp3")
                ])
                self.prepare_playlist()
        dialog.destroy()

    def open_files_mode(self, widget):
        self.menu_box.hide()
        dialog = Gtk.FileChooserDialog(
            title="Seleccionar canciones MP3",
            parent=self,
            action=Gtk.FileChooserAction.OPEN
        )
        dialog.set_select_multiple(True)
        dialog.set_current_folder(self.get_system_music_folder())
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, "Abrir", Gtk.ResponseType.OK)
        
        filter_mp3 = Gtk.FileFilter()
        filter_mp3.set_name("Archivos MP3")
        filter_mp3.add_pattern("*.mp3")
        dialog.add_filter(filter_mp3)

        if dialog.run() == Gtk.ResponseType.OK:
            paths = dialog.get_filenames()
            self.playlist = [p for p in paths if p.lower().endswith(".mp3")]
            self.prepare_playlist()
        dialog.destroy()

    def prepare_playlist(self):
        if self.playlist:
            if self.play_mode == 3:
                self.shuffled_playlist = list(self.playlist)
                random.shuffle(self.shuffled_playlist)
            self.load_track(0)

    def on_toggle_mode(self, widget):
        self.play_mode = (self.play_mode + 1) % 4
        symbols = ["🔁", "🔁¹", "🔂", "🔀"]
        self.btn_mode.set_label(symbols[self.play_mode])
        self.btn_mode.set_tooltip_text(self.mode_tooltips[self.play_mode])

        if self.play_mode == 3:
            self.shuffled_playlist = list(self.playlist)
            random.shuffle(self.shuffled_playlist)
            if self.playlist and 0 <= self.current_index < len(self.playlist):
                current_song = self.playlist[self.current_index]
                if current_song in self.shuffled_playlist:
                    self.current_index = self.shuffled_playlist.index(current_song)

    def on_play_pause(self, widget):
        if not self.playlist:
            return
        if self.is_playing:
            self.player.set_state(Gst.State.PAUSED)
            self.btn_play.set_label("▶")
            self.is_playing = False
        else:
            self.player.set_state(Gst.State.PLAYING)
            self.btn_play.set_label("⏸")
            self.is_playing = True

    def on_next(self, widget):
        active_list = self.shuffled_playlist if self.play_mode == 3 and self.shuffled_playlist else self.playlist
        if not active_list:
            return
        self.load_track(self.current_index + 1)

    def on_prev(self, widget):
        active_list = self.shuffled_playlist if self.play_mode == 3 and self.shuffled_playlist else self.playlist
        if not active_list:
            return
        self.load_track(self.current_index - 1)

    def on_seek_release(self, widget, event):
        val = self.slider.get_value()
        self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT, int(val * Gst.SECOND))
        self.is_seeking = False

    def format_time(self, seconds):
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins}:{secs:02d}"

    def update_progress(self):
        if self.is_playing and not self.is_seeking:
            ok_pos, pos = self.player.query_position(Gst.Format.TIME)
            ok_dur, dur = self.player.query_duration(Gst.Format.TIME)
            if ok_pos and ok_dur and dur > 0:
                pos_sec = pos / Gst.SECOND
                dur_sec = dur / Gst.SECOND
                self.slider.set_range(0, dur_sec)
                self.slider.set_value(pos_sec)
                self.lbl_current.set_text(self.format_time(pos_sec))
                self.lbl_total.set_text(self.format_time(dur_sec))
                
                if pos_sec >= dur_sec - 0.5:
                    if self.play_mode == 2:
                        self.load_track(self.current_index)
                    elif self.play_mode == 0 and self.current_index >= len(self.playlist) - 1:
                        self.player.set_state(Gst.State.PAUSED)
                        self.btn_play.set_label("▶")
                        self.is_playing = False
                    else:
                        self.on_next(None)
        return True

    def on_drag(self, widget, event):
        if event.button == 1:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)

if __name__ == "__main__":
    win = MiniPlayer()
    win.connect("destroy", Gtk.main_quit)
    
    # Capturar la ruta del archivo pasado por parámetros (doble clic desde el sistema)
    if len(sys.argv) > 1:
        file_path = sys.argv[1]
        if os.path.exists(file_path) and file_path.lower().endswith(".mp3"):
            win.playlist = [file_path]
            win.load_track(0)

    win.show_all()
    Gtk.main()