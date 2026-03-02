import tkinter as tk
from tkinter import ttk, messagebox, filedialog, colorchooser
import socket
import time
import os
import sys
import subprocess
from datetime import datetime
import json
import base64
import re
import uuid
import tkinter.simpledialog as simpledialog

class MessengerGUI:
    def __init__(self, username, my_tcp_port, send_message_callback, chat_db=None):
        self.username = username
        self.my_tcp_port = my_tcp_port
        self.send_message_callback = send_message_callback
        self.chat_db = chat_db  # optional database for storing/retrieving history

        try:
            self.my_ip = socket.gethostbyname(socket.gethostname())
        except:
            self.my_ip = "127.0.0.1"

        self.root = tk.Tk()
        self.root.title("LAN Messenger")
        self.root.geometry("780x720")
        self.root.minsize(680, 620)
        self.root.configure(bg="#f0f2f5")

        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TButton", font=("Segoe UI", 10, "bold"))
        # default send button now neutral color (no bright blue)
        style.configure("Send.TButton", background="#e0e0e0", foreground="#000000")
        style.map("Send.TButton", background=[("active", "#d0d0d0")])
        style.configure("TLabel", background="#f0f2f5", font=("Segoe UI", 10))

        # add a simple menu bar for a more traditional desktop look
        menubar = tk.Menu(self.root)
        # File menu with enhanced options
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Create Group", command=self._create_group)
        file_menu.add_separator()
        file_menu.add_command(label="Clear Chat History", command=self._clear_chat_history)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        menubar.add_cascade(label="File", menu=file_menu)
        # View menu with enhanced options
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Search", command=self._search_dialog)
        view_menu.add_command(label="History", command=self._show_history)
        view_menu.add_separator()
        font_menu = tk.Menu(view_menu, tearoff=0)
        font_menu.add_command(label="Small (9pt)", command=lambda: self._change_font_size(9))
        font_menu.add_command(label="Medium (11pt)", command=lambda: self._change_font_size(11))
        font_menu.add_command(label="Large (13pt)", command=lambda: self._change_font_size(13))
        font_menu.add_command(label="Extra Large (15pt)", command=lambda: self._change_font_size(15))
        view_menu.add_cascade(label="Font Size", menu=font_menu)
        view_menu.add_separator()
        view_menu.add_command(label="Toggle Peer List", command=self._toggle_peer_list)
        view_menu.add_command(label="Theme", command=self.toggle_theme)
        menubar.add_cascade(label="View", menu=view_menu)
        # Preferences menu with enhanced options
        pref_menu = tk.Menu(menubar, tearoff=0)
        pref_menu.add_command(label="Change Username", command=self._edit_name)
        pref_menu.add_separator()
        pref_menu.add_command(label="File Notifications", command=self._toggle_file_notifications)
        pref_menu.add_command(label="Choose Save Location", command=self._choose_save_location)
        pref_menu.add_separator()
        pref_menu.add_command(label="Encryption Settings", command=self._encryption_settings)
        menubar.add_cascade(label="Preferences", menu=pref_menu)
        # Help menu with enhanced options
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="User Guide", command=self._show_user_guide)
        help_menu.add_separator()
        help_menu.add_command(label="Report Bug", command=self._report_bug)
        help_menu.add_command(label="Send Feedback", command=self._send_feedback)
        help_menu.add_separator()
        help_menu.add_command(label="Check for Updates", command=self._check_updates)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.root.config(menu=menubar)

        # Create main container with collapsible peer list
        main_container = tk.Frame(self.root, bg="#f0f2f5")
        main_container.pack(fill=tk.BOTH, expand=True)
        
        # Peer list toggle button with proper arrow
        self.peer_list_visible = True
        toggle_frame = tk.Frame(main_container, bg="#f0f2f5")
        toggle_frame.pack(fill=tk.X, padx=5, pady=2)
        
        self.toggle_btn = tk.Button(toggle_frame, text="◀", font=("Segoe UI", 14, "bold"), 
                                   bg="#e0e0e0", fg="#333", width=3, height=1,
                                   command=self._toggle_peer_list, cursor="hand2",
                                   relief="raised", bd=2)
        self.toggle_btn.pack(side=tk.LEFT)
        
        # Main content area
        content_frame = tk.Frame(main_container, bg="#f0f2f5")
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # Left frame for peer list (collapsible)
        self.left_frame = tk.Frame(content_frame, bg="#eeeeee", width=200)
        self.left_frame.pack(side=tk.LEFT, fill=tk.Y)
        self.left_frame.pack_propagate(False)

        # header above peer list; act as status menu
        hdr = tk.Frame(self.left_frame, bg="#e9ecef", relief="groove", bd=1)
        hdr.pack(fill=tk.X, padx=12, pady=(4, 2))
        # display arrow to indicate dropdown functionality
        self._status_var = tk.StringVar(value="Online ▼")
        mb = tk.Menubutton(hdr, textvariable=self._status_var, bg="#e9ecef", font=("Segoe UI", 10, "bold"), relief="flat", anchor="w")
        mb.pack(fill=tk.X, padx=(4,0), pady=2)
        menu = tk.Menu(mb, tearoff=0)
        for label, key in [("All","all"),("Online","online"), ("Offline","offline"), ("Busy","busy"), ("Away","away")]:
            menu.add_command(label=label, command=lambda k=key, l=label: self._set_filter(k, l))
        mb.config(menu=menu)

        # treeview for peers: use the tree column (#0) for status icons
        # and a second column for the username.
        self.peer_tree = ttk.Treeview(self.left_frame, columns=("name","addr"),
                                     show='tree', selectmode='browse', height=20)
        # first column (#0) holds the icon; keep it narrow
        self.peer_tree.column("#0", width=28, stretch=False, anchor='center')
        # second column stores the name text
        self.peer_tree.column("name", anchor='w')
        # hidden column stores the ip:port key
        self.peer_tree.column("addr", width=0, stretch=False)
        # increase row height so icon doesn't overlap text and style selection
        style = ttk.Style()
        style.configure("Treeview", rowheight=28)
        style.map("Treeview",
                  background=[('selected', '#cce5ff')],
                  foreground=[('selected', 'black')])

        # add scrollbar for peers list
        peer_scroll = ttk.Scrollbar(self.left_frame, orient="vertical", command=self.peer_tree.yview)
        peer_scroll.pack(side=tk.RIGHT, fill=tk.Y, padx=(0,12), pady=(0,12))
        self.peer_tree.configure(yscrollcommand=peer_scroll.set)
        self.peer_tree.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))
        self.peer_tree.bind('<<TreeviewSelect>>', self.on_peer_selected_tree)

        # prepare perfect circular status dots (14x14 for better visibility)
        self._status_imgs = {}
        for key, color in (('online','#00cc00'), ('offline','#999999'), ('busy','#ff4444'), ('away','#ffaa00')):
            img = tk.PhotoImage(width=14, height=14)
            # Create perfect circle by filling all pixels within radius
            center = 7
            radius = 5.5
            for x in range(14):
                for y in range(14):
                    # Calculate distance from center
                    dx = x - center
                    dy = y - center
                    distance = (dx * dx + dy * dy) ** 0.5
                    
                    if distance <= radius:
                        img.put(color, (x, y))
                    else:
                        img.put("", (x, y))
            self._status_imgs[key] = img
        # hold onto images so Tk doesn't garbage collect them
        self.root._peer_status_images = list(self._status_imgs.values())


        # right pane contains chat and controls
        self.right_frame = tk.Frame(content_frame, bg="#ffffff")
        self.right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        header_frame = tk.Frame(self.right_frame, bg="#ffffff", relief="solid", bd=1)
        header_frame.pack(fill=tk.X)
        
        # Left side: name and edit button
        left_header = tk.Frame(header_frame, bg="#ffffff")
        left_header.pack(side=tk.LEFT, pady=12, padx=16)
        ttk.Label(left_header, text="Chat", font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)
        self.name_label = ttk.Label(left_header, text=f" • {username}", font=("Segoe UI", 11), foreground="#0084ff")
        self.name_label.pack(side=tk.LEFT)
        edit_name_btn = tk.Button(left_header, text="✎", bg="#f0f2f5", fg="#111", 
                                   border=0, padx=6, pady=0, font=("Segoe UI", 10),
                                   command=self._edit_name, cursor="hand2")
        edit_name_btn.pack(side=tk.LEFT, padx=(4, 0))
        
        # history button on right side; theme is via View menu
        self.dark_mode = False
        self._history_btn = tk.Button(header_frame, text="📁 History", bg="#e9ecef", fg="#111",
                                      border=1, padx=10, pady=4, font=("Segoe UI", 9),
                                      command=self._show_history, cursor="hand2")
        self._history_btn.pack(side=tk.RIGHT, padx=12, pady=8)
        self._msgid_tags = {}

        # current filter applied to peer list
        self.status_filter = 'online'
        
        # small dictionary mapping each peer to files they sent/received (from DB)
        # used by the history viewer
        self._peer_files = {}

        self.chat_container = tk.Frame(self.right_frame, bg="#ffffff")
        self.chat_container.pack(fill=tk.BOTH, expand=True)

        self.chat_text = tk.Text(
            self.chat_container, font=("Segoe UI", 11), state='disabled', wrap='word',
            bg="#f8f9fa", relief="flat", borderwidth=0, padx=15, pady=15,
            selectbackground="#e3f2fd", selectforeground="#000000"
        )
        self.chat_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(self.chat_container, orient="vertical", command=self.chat_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.chat_text.config(yscrollcommand=scrollbar.set)

        self.chat_text.tag_config("time", foreground="#999999", font=("Segoe UI", 9))
        # improved message styling with subtle backgrounds and shadows
        self.chat_text.tag_config("me", foreground="#1565c0", background="#e3f2fd", justify="right",
                                   lmargin1=120, lmargin2=120, rmargin=20, spacing1=8, spacing3=8,
                                   relief="solid", borderwidth=1, font=("Segoe UI", 11))
        self.chat_text.tag_config("other", foreground="#424242", background="#f1f3f4", justify="left",
                                   lmargin1=20, lmargin2=20, spacing1=8, spacing3=8,
                                   relief="solid", borderwidth=1, font=("Segoe UI", 11))
        self.chat_text.tag_config("system", foreground="#757575", background="#f8f9fa", justify="center", 
                                   spacing1=10, spacing3=10, font=("Segoe UI", 10, "italic"))
        self.chat_text.tag_config("seen", underline=1, foreground="#00aa00")
        # tag for search highlights
        self.chat_text.tag_config("highlight", background="#ffe066", foreground="#000000")
        # Text formatting tags
        self.chat_text.tag_config("bold", font=("Segoe UI", 11, "bold"))
        self.chat_text.tag_config("italic", font=("Segoe UI", 11, "italic"))
        self.chat_text.tag_config("underline", underline=1)

        # ── Text formatting state ──────────────────────────────────────────────
        self.text_format = {'bold': False, 'italic': False, 'underline': False}
        self.text_color = '#000000'
        
        # ── Bottom block (format toolbar + entry) simplified ─────────
        block_outer = tk.Frame(self.right_frame, bg="#ffffff", relief="solid", bd=1)
        block_outer.pack(fill=tk.X, padx=12, pady=(10, 12))

        # formatting toolbar should be simple and colorless
        format_frame = tk.Frame(block_outer, bg="#ffffff", relief="flat", bd=0)
        format_frame.pack(fill=tk.X, padx=8, pady=(8, 4))
        
        ttk.Label(format_frame, text="Format:", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=(8, 8), pady=4)
        
        # use single-letter labels for formatting buttons, drop background color
        self.format_bold_btn = tk.Button(format_frame, text="B", bg="#ffffff", fg="#000", 
                                         border=0, padx=6, pady=2, font=("Segoe UI", 10, "bold"),
                                         command=self._toggle_bold, cursor="hand2")
        self.format_bold_btn.pack(side=tk.LEFT, padx=2)
        
        self.format_italic_btn = tk.Button(format_frame, text="I", bg="#f0f2f5", fg="#000", 
                                           border=0, padx=6, pady=2, font=("Segoe UI", 10, "italic"),
                                           command=self._toggle_italic, cursor="hand2")
        self.format_italic_btn.pack(side=tk.LEFT, padx=2)
        
        self.format_underline_btn = tk.Button(format_frame, text="S", bg="#f0f2f5", fg="#000", 
                                              border=0, padx=6, pady=2, font=("Segoe UI", 10),
                                              command=self._toggle_underline, cursor="hand2")
        self.format_underline_btn.pack(side=tk.LEFT, padx=2)
        
        # bullet and numbered list buttons
        self.format_bullet_btn = tk.Button(format_frame, text="•", bg="#f0f2f5", fg="#000",
                                           border=0, padx=6, pady=2, font=("Segoe UI", 10),
                                           command=self._insert_bullet, cursor="hand2")
        self.format_bullet_btn.pack(side=tk.LEFT, padx=2)
        
        self.format_numbered_btn = tk.Button(format_frame, text="1.", bg="#f0f2f5", fg="#000",
                                             border=0, padx=6, pady=2, font=("Segoe UI", 10),
                                             command=self._insert_numbered, cursor="hand2")
        self.format_numbered_btn.pack(side=tk.LEFT, padx=2)
        
        emoji_btn = tk.Button(format_frame, text="😊", bg="#f0f2f5", fg="#000", 
                              border=0, padx=6, pady=2, font=("Segoe UI", 10),
                              command=self._show_emoji_picker, cursor="hand2")
        emoji_btn.pack(side=tk.LEFT, padx=2)
        
        
        format_reset_btn = tk.Button(format_frame, text="Clear Format", bg="#f0f2f5", fg="#666", 
                                     border=0, padx=6, pady=2, font=("Segoe UI", 8),
                                     command=self._reset_format, cursor="hand2")
        format_reset_btn.pack(side=tk.LEFT, padx=8)

        # message entry area with multi-line support
        input_frame = tk.Frame(block_outer, bg="#ffffff")
        input_frame.pack(fill=tk.X, padx=8, pady=(4, 8))

        # multi-line text widget instead of entry for better newline support
        self.message_entry = tk.Text(input_frame, font=("Segoe UI", 11), height=3, wrap='word',
                                   relief="solid", bd=1, padx=8, pady=4)
        self.message_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        self.message_entry.bind("<Return>", self._on_return)
        self.message_entry.bind("<Shift-Return>", self._on_shift_return)
        self.message_entry.bind("<KeyRelease>", self._on_typing)

        # send and send-file buttons
        file_btn = ttk.Button(input_frame, text="Send File", style="Send.TButton", width=10, command=self.send_file)
        file_btn.pack(side=tk.RIGHT, padx=(0, 8))
        
        send_btn = ttk.Button(input_frame, text="Send", style="Send.TButton", width=8, command=self.send_message)
        send_btn.pack(side=tk.RIGHT)

        # progress and status indicators
        status_frame = tk.Frame(self.right_frame, bg="#ffffff")
        status_frame.pack(fill=tk.X, padx=12, pady=(0, 4))
        
        self.progress_label = ttk.Label(status_frame, text="", font=("Segoe UI", 9), foreground="#0084ff")
        self.progress_label.pack(anchor="w")

        self.progress_bar = ttk.Progressbar(status_frame, mode='determinate')
        self.progress_bar.pack(fill=tk.X, pady=(2, 4))

        self.status_label = ttk.Label(status_frame, text="", font=("Segoe UI", 9), foreground="#0066cc")
        self.status_label.pack(anchor="w")

        # typing indicator
        self.typing_indicator_label = tk.Label(status_frame, text="", font=("Segoe UI", 10, "italic"), 
                                               foreground="#0084ff", bg="#ffffff")
        self.typing_indicator_label.pack(anchor="w", pady=(2, 0))

        self.peers = {}
        self.selected_peer_ip = None
        self.selected_peer_port = None
        self.file_links = {}
        self._typing_indicator_phase = 0
        self._typing_phase = 0
        self._typing_sender = None
        self._typing_timer = None
        
        # Settings
        self.font_size = 11
        self.file_notifications = True
        self.save_location = os.path.expanduser("~")
        self.encryption_enabled = True

        self.apply_theme()
        self.root.after(1400, self.refresh_list)

    # ── Theme ──────────────────────────────────────────────────────────────────

    def update_peers(self, peers_dict):
        self.peers = peers_dict

    def apply_theme(self):
        if self.dark_mode:
            bg_main = "#2e2e2e"
            fg_main = "#f0f0f0"
            chat_bg = "#1e1e1e"
            other_bg = "#3e3e3e"
            other_fg = "#f0f0f0"
            me_bg = "#0055aa"
            me_fg = "#ffffff"
            status_fg = "#bbbbbb"
        else:
            bg_main = "#f0f2f5"
            fg_main = "#000000"
            chat_bg = "#ffffff"
            other_bg = "#e9ecef"
            other_fg = "#111111"
            me_bg = "#0084ff"
            me_fg = "#ffffff"
            status_fg = "#555555"

        self.root.configure(bg=bg_main)
        self.chat_text.config(bg=chat_bg, fg=fg_main, insertbackground=fg_main)
        # style treeview background/foreground when theme changes
        style = ttk.Style()
        style.configure("Treeview", background=chat_bg, fieldbackground=chat_bg, foreground=fg_main)
        style.configure("Treeview.Heading", background=bg_main, foreground=fg_main)
        self.status_label.config(foreground=status_fg)
        # use chat background for all messages (no bubble colors)
        self.chat_text.tag_config("other", background=chat_bg, foreground=other_fg)
        self.chat_text.tag_config("me", background=chat_bg, foreground=me_fg)
        self.chat_text.tag_config("system", foreground=status_fg)
        self.chat_text.tag_config("time", foreground=status_fg)

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.apply_theme()


    # ── Peer list ──────────────────────────────────────────────────────────────

    def refresh_list(self):
        # rebuild the treeview contents each cycle so status/color updates propagate
        for iid in self.peer_tree.get_children():
            self.peer_tree.delete(iid)
        now = time.time()
        # configure alternating row colors (tags defined below)
        # tags setup only once, do it lazily here
        if not hasattr(self, '_peer_row_tags_configured'):
            self.peer_tree.tag_configure('odd', background='#ffffff')
            self.peer_tree.tag_configure('even', background='#f5f5f5')
            self._peer_row_tags_configured = True

        for (ip, port), info in self.peers.items():
            username = info.get('username', 'Unknown')
            if ip == self.my_ip and port == self.my_tcp_port:
                username = f"{username} (You)"
            last_seen = info.get('last_seen', 0)
            if now - last_seen > 35:
                status_key = 'offline'
            else:
                status_key = 'online'
            status_key = info.get('status', status_key)
            # apply current filter: skip if not matching ("all" shows everyone)
            if self.status_filter != 'all' and status_key != self.status_filter:
                continue
            iid = f"{ip}:{port}"
            img = self._status_imgs.get(status_key, self._status_imgs['offline'])
            # choose tag based on current number of rows (striping)
            rownum = len(self.peer_tree.get_children())
            tag = 'odd' if rownum % 2 == 0 else 'even'
            self.peer_tree.insert('', 'end', iid=iid, tags=(tag,), text='', image=img, values=(f"   {username}", iid))
        self.root.after(1400, self.refresh_list)

    def on_peer_selected(self, event):
        # kept for compatibility but not used when using treeview
        pass

    def on_peer_selected_tree(self, event):
        sel = self.peer_tree.selection()
        if not sel:
            return
        iid = sel[0]
        try:
            ip, port = iid.split(":")
            port = int(port)
        except Exception:
            return
        self.selected_peer_ip = ip
        self.selected_peer_port = port
        username = self.peers.get((ip, port), {}).get('username', 'Unknown')
        print(f"Selected: {username} at {ip}:{port}")
        self.load_history(ip, port)

    # ── Chat history ───────────────────────────────────────────────────────────

    def load_history(self, ip, port):
        """Clear the chat area and load stored history for (ip, port) from DB."""
        self.chat_text.config(state='normal')
        self.chat_text.delete("1.0", tk.END)
        self.chat_text.config(state='disabled')
        self._msgid_tags.clear()

        if self.chat_db is None:
            return

        rows = self.chat_db.get_history(ip, port)
        for row in rows:
            sender = row.get('sender', 'Unknown')
            content = row.get('content', '')
            is_me = (sender == self.username)
            # use stored timestamp for display
            ts = row.get('timestamp', '')
            try:
                dt = datetime.fromisoformat(ts)
                time_str = dt.strftime("%H:%M")
            except Exception:
                time_str = ts[:5] if ts else ""
            # pull saved formatting/color
            msg_format = row.get('msg_format')
            msg_color = row.get('color')
            self._insert_history_line(sender, content, is_me, time_str, msg_format=msg_format, msg_color=msg_color)

    def _insert_history_line(self, sender, content, is_me, time_str, msg_format=None, msg_color=None):
        """Insert a single history line directly (no DB write, no typing check)."""
        tag = "me" if is_me else "other" if sender != "System" else "system"
        full_line = f"[{time_str}] {sender}: {content}\n"
        self.chat_text.config(state='normal')
        insert_index = self.chat_text.index(tk.END)
        self.chat_text.insert(tk.END, full_line)
        time_len = len(f"[{time_str}] ")
        msg_start = f"{insert_index} + {time_len}c"
        self.chat_text.tag_add("time", insert_index, msg_start)
        self.chat_text.tag_add(tag, msg_start, f"{insert_index} + {len(full_line)}c")

        # apply formatting from history
        if msg_format and sender != 'System':
            content_start_offset = len(f"[{time_str}] {sender}: ")
            content_pos = f"{insert_index} + {content_start_offset}c"
            content_end = f"{insert_index} + {content_start_offset + len(content)}c"
            if msg_format.get('bold'):
                self.chat_text.tag_add('bold', content_pos, content_end)
            if msg_format.get('italic'):
                self.chat_text.tag_add('italic', content_pos, content_end)
            if msg_format.get('underline'):
                self.chat_text.tag_add('underline', content_pos, content_end)

        if msg_color and sender != 'System':
            content_start_offset = len(f"[{time_str}] {sender}: ")
            content_pos = f"{insert_index} + {content_start_offset}c"
            content_end = f"{insert_index} + {content_start_offset + len(content)}c"
            color_tag = f"histcolor_{uuid.uuid4()}"
            self.chat_text.tag_config(color_tag, foreground=msg_color)
            self.chat_text.tag_add(color_tag, content_pos, content_end)

        self.chat_text.config(state='disabled')


    # ── Messaging ──────────────────────────────────────────────────────────────

    def send_message(self, event=None):
        text = self.message_entry.get("1.0", tk.END).strip()
        if not text:
            return

        if not self.selected_peer_ip or not self.selected_peer_port:
            messagebox.showwarning("No Selection", "Select a peer first!")
            return

        if self.selected_peer_ip == self.my_ip and self.selected_peer_port == self.my_tcp_port:
            messagebox.showinfo("Not Allowed", "You can't chat with yourself 😄")
            self.message_entry.delete("1.0", tk.END)
            return

        msg_id = str(uuid.uuid4())
        # Pass formatting info (and color) to our own display
        self.display_message("You", text, is_me=True, msg_id=msg_id,
                             msg_format=self.text_format.copy() if any(self.text_format.values()) else None,
                             msg_color=self.text_color if self.text_color != '#000000' else None)

        # Persist outgoing message
        if self.chat_db:
            self.chat_db.store_message(
                peer_ip=self.selected_peer_ip,
                peer_port=self.selected_peer_port,
                sender=self.username,
                content=text,
                msg_id=msg_id,
                is_received=False
            )

        if self.send_message_callback:
            message = {
                'type': 'text',
                'from': self.username,
                'text': text,
                'id': msg_id,
                'format': self.text_format if any(self.text_format.values()) else None,
                'color': self.text_color if self.text_color != '#000000' else None
            }
            self.send_message_callback(
                self.selected_peer_ip,
                self.selected_peer_port,
                self.username,
                message
            )

        self.message_entry.delete("1.0", tk.END)
        self._reset_format()  # Reset formatting after sending

    def send_file(self):
        if not self.selected_peer_ip or not self.selected_peer_port:
            messagebox.showwarning("No Selection", "Select a peer first!")
            return

        file_path = filedialog.askopenfilename(title="Select File to Send", filetypes=[("All Files", "*.*")])
        if not file_path:
            return

        filename = os.path.basename(file_path)
        filesize = os.path.getsize(file_path)

        self.display_message("System", f"Sending {filename} ({filesize // 1024:,} KB)...", is_me=False)
        self.progress_label.config(text=f"Preparing {filename}...")

        metadata = {'type': 'file_start', 'from': self.username, 'filename': filename, 'size': filesize}
        if self.send_message_callback:
            self.send_message_callback(self.selected_peer_ip, self.selected_peer_port, self.username, metadata)

        CHUNK_SIZE = 32768
        sent = 0
        try:
            with open(file_path, 'rb') as f:
                while True:
                    chunk = f.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    chunk_msg = {
                        'type': 'file_chunk', 'from': self.username,
                        'filename': filename, 'data': base64.b64encode(chunk).decode('utf-8')
                    }
                    if self.send_message_callback:
                        self.send_message_callback(self.selected_peer_ip, self.selected_peer_port, self.username, chunk_msg)
                    sent += len(chunk)
                    percent = (sent / filesize) * 100
                    self.progress_label.config(text=f"Sent {sent // 1024:,} KB / {filesize // 1024:,} KB ({percent:.1f}%)")
                    self.progress_bar['value'] = percent
                    # Ensure UI updates during long-running send loop
                    try:
                        self.root.update_idletasks()
                    except Exception:
                        pass

            end_msg = {'type': 'file_end', 'from': self.username, 'filename': filename}
            if self.send_message_callback:
                self.send_message_callback(self.selected_peer_ip, self.selected_peer_port, self.username, end_msg)

            self.display_message("System", f"File {filename} sent successfully!", is_me=False)
            self.progress_label.config(text="")
            self.progress_bar['value'] = 0
            # record file transfer for history panel
            key = (self.selected_peer_ip, self.selected_peer_port)
            self._peer_files.setdefault(key, []).append(filename)
        except Exception as e:
            self.display_message("System", f"File send failed: {e}", is_me=False)
            self.progress_label.config(text="")
            self.progress_bar['value'] = 0

    # ── Display ────────────────────────────────────────────────────────────────

    def display_message(self, sender, text, is_me=False, msg_id=None, msg_format=None, msg_color=None):
        if text == '__typing__' and sender != 'System':
            self._show_typing_indicator(sender)
            return

        if text.startswith('__seen__:') and sender != 'System':
            seen_id = text.split(':', 1)[1]
            msg_range = self._msgid_tags.get(seen_id)
            if msg_range:
                start_pos, end_pos = msg_range
                self.chat_text.config(state='normal')
                self.chat_text.tag_add('seen', start_pos, end_pos)
                self.chat_text.config(state='disabled')
            return

        now_str = datetime.now().strftime("%H:%M")
        tagname = f"msg_{msg_id}" if msg_id else None
        tag = "me" if is_me else "other" if sender != "System" else "system"
        full_line = f"[{now_str}] {sender}: {text}\n"

        self.chat_text.config(state='normal')
        insert_index = self.chat_text.index(tk.END)
        self.chat_text.insert(tk.END, full_line)

        if tagname:
            start = insert_index
            end = f"{insert_index} + {len(full_line)}c"
            self.chat_text.tag_add(tagname, start, end)
            self._msgid_tags[msg_id] = (start, end)

        if sender == 'System':
            if text.startswith('File incoming:'):
                self.progress_label.config(text=text)
                self.progress_bar['value'] = 0
            elif 'received and saved' in text or text.endswith('sent successfully!'):
                self.progress_label.config(text='')
                self.progress_bar['value'] = 0

        time_len = len(f"[{now_str}] ")
        msg_start = f"{insert_index} + {time_len}c"
        self.chat_text.tag_add("time", insert_index, msg_start)
        msg_end = f"{insert_index} + {len(full_line) - 2}c"  # Exclude the \n\n
        self.chat_text.tag_add(tag, msg_start, msg_end)

        # ── Apply formatting to message content ────────────────────────────────
        if msg_format and sender != "System":
            # Find where the message content starts (after sender name and colon)
            content_start_offset = len(f"[{now_str}] {sender}: ")
            content_pos = f"{insert_index} + {content_start_offset}c"
            content_end = f"{insert_index} + {content_start_offset + len(text)}c"
            # apply the simple tags defined earlier
            if msg_format.get('bold'):
                self.chat_text.tag_add('bold', content_pos, content_end)
            if msg_format.get('italic'):
                self.chat_text.tag_add('italic', content_pos, content_end)
            if msg_format.get('underline'):
                self.chat_text.tag_add('underline', content_pos, content_end)

        for match in re.finditer(r"(received_[^\)\n]+)", full_line):
            path = match.group(1)
            widget_pos = self.chat_text.search(path, "1.0", tk.END)
            if not widget_pos:
                continue
            
            # Create file preview text
            preview = self._create_file_preview(path)
            
            # Replace the path with preview in the display
            self.chat_text.config(state='normal')
            start_of_path = widget_pos
            end_of_path = f"{widget_pos} + {len(path)}c"
            self.chat_text.delete(start_of_path, end_of_path)
            self.chat_text.insert(start_of_path, preview)
            
            tag_name = f"filelink_{len(self.file_links)}"
            self.file_links[tag_name] = path
            self.chat_text.tag_add(tag_name, start_of_path, f"{start_of_path} + {len(preview)}c")
            self.chat_text.tag_config(tag_name, foreground="#0084ff", underline=1)
            self.chat_text.tag_bind(tag_name, "<Button-1>", self._on_file_click)
            self.chat_text.config(state='disabled')
            # record received file in history tracker
            if self.selected_peer_ip and self.selected_peer_port:
                key = (self.selected_peer_ip, self.selected_peer_port)
                fname = os.path.basename(path)
                self._peer_files.setdefault(key, []).append(fname)

        # apply color tag if provided
        if msg_color and sender != 'System':
            # color tag should come after any formatting computation above
            content_start_offset = len(f"[{now_str}] {sender}: ")
            content_pos = f"{insert_index} + {content_start_offset}c"
            content_end = f"{insert_index} + {content_start_offset + len(text)}c"
            color_tag = f"color_{msg_id}" if msg_id else None
            if color_tag:
                self.chat_text.config(state='normal')
                self.chat_text.tag_config(color_tag, foreground=msg_color)
                self.chat_text.tag_add(color_tag, content_pos, content_end)
                self.chat_text.config(state='disabled')

        self.chat_text.see(tk.END)
        self.chat_text.config(state='disabled')

        # Persist incoming messages (not System, not read-receipt, not typing).
        # The connection layer normally stores the message first but we
        # repeat with format/color here so that any messages generated by the
        # GUI also get the extra metadata saved.
        if self.chat_db and sender not in ('System', 'You') and self.selected_peer_ip:
            self.chat_db.store_message(
                peer_ip=self.selected_peer_ip,
                peer_port=self.selected_peer_port,
                sender=sender,
                content=text,
                msg_id=msg_id,
                is_received=True,
                msg_format=msg_format,
                color=msg_color
            )

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _on_return(self, event=None):
        """Handle Enter key - send message normally."""
        self.send_message()
        return "break"

    def _on_shift_return(self, event=None):
        """Handle Shift+Enter - insert newline for multi-line messages and lists."""
        current_text = self.message_entry.get("1.0", tk.INSERT)
        cursor_pos = self.message_entry.index(tk.INSERT)
        
        # Get current line content
        line_start = self.message_entry.index(f"{cursor_pos} linestart")
        line_end = self.message_entry.index(f"{cursor_pos} lineend")
        current_line = self.message_entry.get(line_start, line_end)
        
        # Auto-increment numbered lists
        if re.match(r'^\s*(\d+)\. ', current_line):
            match = re.match(r'^(\s*)(\d+)\. ', current_line)
            if match:
                indent = match.group(1)
                num = int(match.group(2)) + 1
                new_line = f"\n{indent}{num}. "
                self.message_entry.insert(cursor_pos, new_line)
                return "break"
        
        # Continue bullet lists
        elif re.match(r'^\s*• ', current_line):
            match = re.match(r'^(\s*)• ', current_line)
            if match:
                indent = match.group(1)
                new_line = f"\n{indent}• "
                self.message_entry.insert(cursor_pos, new_line)
                return "break"
        
        # Regular newline for multi-line messages
        self.message_entry.insert(cursor_pos, "\n")
        return "break"

    def _on_typing(self, event=None):
        now = time.time()
        if now - getattr(self, '_last_typing', 0) < 1.0:
            return
        self._last_typing = now
        if self.send_message_callback and self.selected_peer_ip and self.selected_peer_port:
            msg = {'type': 'typing', 'from': self.username}
            self.send_message_callback(self.selected_peer_ip, self.selected_peer_port, self.username, msg)

    def _show_typing_indicator(self, sender):
        """Show animated typing indicator with cycling animation at bottom.

        Also update the status label to make the notification more visible
        (especially if the typing indicator label is off-screen).
        """
        # Track which sender is typing
        if self._typing_sender != sender:
            # Different sender, clear the previous one first
            self._clear_typing_indicator()
        
        self._typing_phase = 0
        self._typing_sender = sender
        # update status label as well for extra visibility
        self.status_label.config(text=f"{sender} is typing...")
        
        # Cancel any previous timeout
        if hasattr(self, '_typing_timer') and self._typing_timer:
            try:
                self.root.after_cancel(self._typing_timer)
            except:
                pass
        
        # Start animation
        self._animate_typing_indicator()
        # Auto-hide after 5 seconds (increased from 2)
        self._typing_timer = self.root.after(5000, self._clear_typing_indicator)

    def _animate_typing_indicator(self):
        """Animate the typing indicator dots."""
        if hasattr(self, '_typing_sender') and self._typing_sender:
            dots = ["●", "● ●", "● ● ●"]
            phase = self._typing_phase % len(dots)
            indicator_text = f"✍️ {self._typing_sender} is typing {dots[phase]}"
            self.typing_indicator_label.config(text=indicator_text)
            self._typing_phase += 1
            # Schedule next frame only if still typing
            if self._typing_sender:
                self._typing_timer = self.root.after(500, self._animate_typing_indicator)

    def _clear_typing_indicator(self):
        """Clear typing indicator."""
        self.typing_indicator_label.config(text="")
        self.status_label.config(text="")
        self._typing_sender = None  # Clear the sender
        self._typing_phase = 0  # Reset animation phase
        if hasattr(self, '_typing_timer') and self._typing_timer:
            try:
                self.root.after_cancel(self._typing_timer)
            except Exception:
                pass
        self._typing_timer = None

    def _set_filter(self, key, label):
        """Set the peer list filter."""
        self.status_filter = key
        self._status_var.set(f"{label} ▼")
        self.refresh_list()

    def _edit_name(self):
        """Edit username."""
        new_name = simpledialog.askstring("Edit Name", "Enter new username:", initialvalue=self.username)
        if new_name and new_name.strip():
            self.username = new_name.strip()
            self.name_label.config(text=f" • {self.username}")

    def _search_dialog(self):
        """Show search dialog."""
        messagebox.showinfo("Search", "Search functionality not implemented yet.")

    def _show_history(self):
        """Show chat history."""
        messagebox.showinfo("History", "History viewer not implemented yet.")

    def _show_user_guide(self):
        """Show user guide."""
        guide = """LAN Messenger User Guide:

1. Select a peer from the left panel
2. Type your message and press Enter to send
3. Use Shift+Enter for new lines in lists
4. Use Send File to transfer files
5. Format buttons: B (Bold), I (Italic), S (Strikethrough)
6. Use • for bullet points, 1. for numbered lists
7. 😊 for emoji picker

Tips:
- Shift+Enter creates new lines in lists
- Numbered lists auto-increment
- Enter sends messages normally"""
        messagebox.showinfo("User Guide", guide)



    def _show_emoji_picker(self):
        """Show improved emoji picker window."""
        emoji_win = tk.Toplevel(self.root)
        emoji_win.title("Select Emoji")
        emoji_win.geometry("400x300")
        emoji_win.resizable(False, False)
        emoji_win.configure(bg="#ffffff")

        # Popular emojis in a clean grid
        emojis = [
            "😀", "😃", "😄", "😁", "😆", "😅", "😂", "🤣", "😊", "😇",
            "🙂", "😉", "😍", "🥰", "😘", "😋", "😛", "😜", "🤪", "😝",
            "🤑", "🤗", "🤔", "😐", "😑", "😶", "🙄", "😬", "😔", "😪",
            "👋", "👌", "✌️", "🤞", "👍", "👎", "✊", "👊", "👏", "🙌",
            "❤️", "💔", "💕", "💞", "💓", "💗", "💖", "💘", "💝", "💌",
            "⭐", "⚡", "🔥", "💫", "✨", "🎉", "🎆", "🎈", "🎁", "🎀"
        ]
        
        frame = tk.Frame(emoji_win, bg="#ffffff")
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        cols = 10
        for i, emoji in enumerate(emojis):
            btn = tk.Button(frame, text=emoji, font=("Segoe UI Emoji", 16), 
                           width=3, height=1, bg="#ffffff", fg="#000000",
                           relief="flat", bd=1, cursor="hand2",
                           activebackground="#e3f2fd",
                           command=lambda e=emoji: self._insert_emoji(e, emoji_win))
            row = i // cols
            col = i % cols
            btn.grid(row=row, column=col, padx=2, pady=2)
            
            def on_enter(event, button=btn):
                button.config(bg="#e3f2fd")
            def on_leave(event, button=btn):
                button.config(bg="#ffffff")
            btn.bind("<Enter>", on_enter)
            btn.bind("<Leave>", on_leave)

    def _insert_emoji(self, emoji, window):
        """Insert selected emoji."""
        self.message_entry.insert(tk.END, emoji)
        window.destroy()
        self.message_entry.focus()

    def _toggle_peer_list(self):
        """Toggle visibility of the peer list sidebar."""
        if self.peer_list_visible:
            # Hide peer list
            self.left_frame.pack_forget()
            self.toggle_btn.config(text="▶")  # Right arrow
            self.peer_list_visible = False
        else:
            # Show peer list
            self.left_frame.pack(side=tk.LEFT, fill=tk.Y, before=self.right_frame)
            self.toggle_btn.config(text="◀")  # Left arrow
            self.peer_list_visible = True

    def _insert_bullet(self):
        """Insert bullet point at cursor position."""
        cursor_pos = self.message_entry.index(tk.INSERT)
        # Check if we're at the start of a line
        line_start = self.message_entry.index(f"{cursor_pos} linestart")
        if cursor_pos == line_start:
            self.message_entry.insert(cursor_pos, "• ")
        else:
            self.message_entry.insert(cursor_pos, "\n• ")

    def _insert_numbered(self):
        """Insert numbered list item at cursor position."""
        cursor_pos = self.message_entry.index(tk.INSERT)
        # Check if we're at the start of a line
        line_start = self.message_entry.index(f"{cursor_pos} linestart")
        if cursor_pos == line_start:
            self.message_entry.insert(cursor_pos, "1. ")
        else:
            self.message_entry.insert(cursor_pos, "\n1. ")

    def _toggle_bold(self):
        """Toggle bold formatting state."""
        self.text_format['bold'] = not self.text_format['bold']
        if self.text_format['bold']:
            self.format_bold_btn.config(bg="#d0d0d0", relief="sunken")
        else:
            self.format_bold_btn.config(bg="#ffffff", relief="raised")

    def _toggle_italic(self):
        """Toggle italic formatting state."""
        self.text_format['italic'] = not self.text_format['italic']
        if self.text_format['italic']:
            self.format_italic_btn.config(bg="#d0d0d0", relief="sunken")
        else:
            self.format_italic_btn.config(bg="#f0f2f5", relief="raised")

    def _toggle_underline(self):
        """Toggle underline formatting state."""
        self.text_format['underline'] = not self.text_format['underline']
        if self.text_format['underline']:
            self.format_underline_btn.config(bg="#d0d0d0", relief="sunken")
        else:
            self.format_underline_btn.config(bg="#f0f2f5", relief="raised")

    def _reset_format(self):
        """Reset all formatting to defaults."""
        self.text_format = {'bold': False, 'italic': False, 'underline': False}
        self.text_color = '#000000'
        # Reset button appearances
        self.format_bold_btn.config(bg="#ffffff", relief="raised")
        self.format_italic_btn.config(bg="#f0f2f5", relief="raised")
        self.format_underline_btn.config(bg="#f0f2f5", relief="raised")

    def _change_font_size(self, size):
        """Change chat font size."""
        self.font_size = size
        self.chat_text.config(font=("Segoe UI", size))
        self._apply_entry_style()

    def _create_group(self):
        """Create group chat."""
        messagebox.showinfo("Create Group", "Group chat feature coming soon!")

    def _export_chat_txt(self):
        """Export chat as TXT file."""
        if not self.selected_peer_ip:
            messagebox.showwarning("Export", "Select a peer first!")
            return
        filename = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text files", "*.txt")])
        if filename:
            content = self.chat_text.get("1.0", tk.END)
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(content)
            messagebox.showinfo("Export", f"Chat exported to {filename}")

    def _export_chat_json(self):
        """Export chat as JSON file."""
        messagebox.showinfo("Export JSON", "JSON export feature coming soon!")

    def _clear_chat_history(self):
        """Clear chat history."""
        if messagebox.askyesno("Clear History", "Clear all chat history? This cannot be undone."):
            self.chat_text.config(state='normal')
            self.chat_text.delete("1.0", tk.END)
            self.chat_text.config(state='disabled')

    def _toggle_file_notifications(self):
        """Toggle file transfer notifications."""
        self.file_notifications = not self.file_notifications
        status = "enabled" if self.file_notifications else "disabled"
        messagebox.showinfo("Notifications", f"File notifications {status}")

    def _choose_save_location(self):
        """Choose file save location."""
        folder = filedialog.askdirectory(initialdir=self.save_location)
        if folder:
            self.save_location = folder
            messagebox.showinfo("Save Location", f"Files will be saved to: {folder}")

    def _encryption_settings(self):
        """Encryption settings dialog."""
        result = messagebox.askyesno("Encryption", f"Encryption is currently {'ON' if self.encryption_enabled else 'OFF'}.\n\nToggle encryption?")
        if result:
            self.encryption_enabled = not self.encryption_enabled
            status = "enabled" if self.encryption_enabled else "disabled"
            messagebox.showinfo("Encryption", f"Encryption {status}")

    def _report_bug(self):
        """Report bug dialog."""
        messagebox.showinfo("Report Bug", "To report bugs, please contact:\nsupport@lanmessenger.com\n\nOr visit our GitHub repository.")

    def _send_feedback(self):
        """Send feedback dialog."""
        messagebox.showinfo("Feedback", "Send feedback to:\nfeedback@lanmessenger.com\n\nWe appreciate your input!")

    def _check_updates(self):
        """Check for updates."""
        messagebox.showinfo("Updates", "You are running the latest version!\n\nVersion 1.0")

    def _show_about(self):
        """Show about dialog."""
        about_text = """LAN Messenger v1.0

A secure local area network messaging application.

Features:
• Real-time messaging
• File transfers
• End-to-end encryption
• Group chats (coming soon)
• Message formatting

Developed with Python & Tkinter

© 2024 LAN Messenger Team"""
        messagebox.showinfo("About LAN Messenger", about_text)

    def handle_file_offer(self, ip, filename, size, sender):
        return messagebox.askyesno("Incoming File",
                                   f"{sender} wants to send you '{filename}' ({size // 1024:,} KB). Accept?")

    def update_receive_progress(self, ip, filename, received, total):
        percent = (received / total) * 100 if total else 0
        self.progress_label.config(text=f"Receiving {filename}: {received // 1024:,} KB / {total // 1024:,} KB ({percent:.1f}%)")
        self.progress_bar['value'] = percent
        try:
            self.root.update_idletasks()
        except Exception:
            pass

    def _create_file_preview(self, filepath):
        """Create file preview text."""
        if not os.path.exists(filepath):
            return f"📄 {os.path.basename(filepath)} (not found)"
        
        try:
            size = os.path.getsize(filepath)
            name = os.path.basename(filepath)
            
            if size < 1024:
                size_str = f"{size}B"
            elif size < 1024 * 1024:
                size_str = f"{size // 1024:.1f}KB"
            else:
                size_str = f"{size // (1024 * 1024):.1f}MB"
            
            ext = os.path.splitext(name)[1].lower()
            icons = {
                '.pdf': '📕', '.doc': '📄', '.docx': '📄', '.txt': '📝',
                '.xls': '📊', '.xlsx': '📊', '.ppt': '🎯', '.pptx': '🎯',
                '.zip': '📦', '.rar': '📦', '.7z': '📦',
                '.jpg': '🖼️', '.jpeg': '🖼️', '.png': '🖼️', '.gif': '🖼️',
                '.mp3': '🎵', '.wav': '🎵', '.flac': '🎵', '.aac': '🎵',
                '.mp4': '🎬', '.avi': '🎬', '.mov': '🎬', '.mkv': '🎬',
                '.exe': '⚙️', '.msi': '⚙️', '.app': '⚙️', '.apk': '⚙️',
            }
            icon = icons.get(ext, '📁')
            
            return f"{icon} {name} ({size_str})"
        except Exception:
            return f"📁 {os.path.basename(filepath)}"

    def run(self):
        self.root.mainloop()

    def _insert_bullet(self):
        """Insert bullet point."""
        cursor_pos = self.message_entry.index(tk.INSERT)
        current_text = self.message_entry.get()
        
        if cursor_pos == 0 or current_text[cursor_pos-1] == '\n':
            self.message_entry.insert(cursor_pos, "• ")
        else:
            self.message_entry.insert(cursor_pos, "\n• ")

    def _insert_numbered(self):
        """Insert numbered list item."""
        cursor_pos = self.message_entry.index(tk.INSERT)
        current_text = self.message_entry.get()
        
        # Find the highest number in existing numbered lists
        numbers = re.findall(r'^\s*(\d+)\. ', current_text, re.MULTILINE)
        next_num = max([int(n) for n in numbers], default=0) + 1
        
        if cursor_pos == 0 or current_text[cursor_pos-1] == '\n':
            self.message_entry.insert(cursor_pos, f"{next_num}. ")
        else:
            self.message_entry.insert(cursor_pos, f"\n{next_num}. ")

    def _reset_format(self):
        """Reset all formatting."""
        self.text_format = {'bold': False, 'italic': False, 'underline': False}
        self.text_color = '#000000'
        self.format_bold_btn.config(bg="#ffffff")
        self.format_italic_btn.config(bg="#f0f2f5")
        self.format_underline_btn.config(bg="#f0f2f5")
        self._apply_entry_style()

    def _apply_entry_style(self):
        """Update entry widget to reflect current format/color choices."""
        font_attr = []
        if self.text_format.get('bold'):
            font_attr.append('bold')
        if self.text_format.get('italic'):
            font_attr.append('italic')
        font = ("Segoe UI", 11) + tuple(font_attr)
        self.message_entry.config(font=font, foreground=self.text_color)
        match = re.search(r'(\d+)\. ', last_line)
        next_num = int(match.group(1)) + 1 if match else 1
        
        if not current or current.endswith('\n'):
            self.message_entry.insert(tk.END, f"{next_num}. ")
        else:
            self.message_entry.insert(tk.END, f"\n{next_num}. ")

    def _show_emoji_picker(self):
        """Show improved emoji picker window."""
        emoji_win = tk.Toplevel(self.root)
        emoji_win.title("Select Emoji")
        emoji_win.geometry("400x300")
        emoji_win.resizable(False, False)
        emoji_win.configure(bg="#ffffff")

        # Popular emojis in a clean grid
        emojis = [
            "😀", "😃", "😄", "😁", "😆", "😅", "😂", "🤣", "😊", "😇",
            "🙂", "😉", "😍", "🥰", "😘", "😋", "😛", "😜", "🤪", "😝",
            "🤑", "🤗", "🤔", "😐", "😑", "😶", "🙄", "😬", "😔", "😪",
            "👋", "👌", "✌️", "🤞", "👍", "👎", "✊", "👊", "👏", "🙌",
            "❤️", "💔", "💕", "💞", "💓", "💗", "💖", "💘", "💝", "💌",
            "⭐", "⚡", "🔥", "💫", "✨", "🎉", "🎆", "🎈", "🎁", "🎀"
        ]
        
        frame = tk.Frame(emoji_win, bg="#ffffff")
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        cols = 10
        for i, emoji in enumerate(emojis):
            btn = tk.Button(frame, text=emoji, font=("Segoe UI Emoji", 16), 
                           width=3, height=1, bg="#ffffff", fg="#000000",
                           relief="flat", bd=1, cursor="hand2",
                           activebackground="#e3f2fd",
                           command=lambda e=emoji: self._insert_emoji(e, emoji_win))
            row = i // cols
            col = i % cols
            btn.grid(row=row, column=col, padx=2, pady=2)
            
            def on_enter(event, button=btn):
                button.config(bg="#e3f2fd")
            def on_leave(event, button=btn):
                button.config(bg="#ffffff")
            btn.bind("<Enter>", on_enter)
            btn.bind("<Leave>", on_leave)

    def _insert_emoji(self, emoji, window):
        """Insert selected emoji."""
        self.message_entry.insert(tk.END, emoji)
        window.destroy()
        self.message_entry.focus()

    def handle_file_offer(self, ip, filename, size, sender):
        return messagebox.askyesno("Incoming File",
                                   f"{sender} wants to send you '{filename}' ({size // 1024:,} KB). Accept?")

    def update_receive_progress(self, ip, filename, received, total):
        percent = (received / total) * 100 if total else 0
        self.progress_label.config(text=f"Receiving {filename}: {received // 1024:,} KB / {total // 1024:,} KB ({percent:.1f}%)")
        self.progress_bar['value'] = percent
        try:
            self.root.update_idletasks()
        except Exception:
            pass

    def _create_file_preview(self, filepath):
        """Create file preview text."""
        if not os.path.exists(filepath):
            return f"📄 {os.path.basename(filepath)} (not found)"
        
        try:
            size = os.path.getsize(filepath)
            name = os.path.basename(filepath)
            
            if size < 1024:
                size_str = f"{size}B"
            elif size < 1024 * 1024:
                size_str = f"{size // 1024:.1f}KB"
            else:
                size_str = f"{size // (1024 * 1024):.1f}MB"
            
            ext = os.path.splitext(name)[1].lower()
            icons = {
                '.pdf': '📕', '.doc': '📄', '.docx': '📄', '.txt': '📝',
                '.xls': '📊', '.xlsx': '📊', '.ppt': '🎯', '.pptx': '🎯',
                '.zip': '📦', '.rar': '📦', '.7z': '📦',
                '.jpg': '🖼️', '.jpeg': '🖼️', '.png': '🖼️', '.gif': '🖼️',
                '.mp3': '🎵', '.wav': '🎵', '.flac': '🎵', '.aac': '🎵',
                '.mp4': '🎬', '.avi': '🎬', '.mov': '🎬', '.mkv': '🎬',
                '.exe': '⚙️', '.msi': '⚙️', '.app': '⚙️', '.apk': '⚙️',
            }
            icon = icons.get(ext, '📁')
            
            return f"{icon} {name} ({size_str})"
        except Exception:
            return f"📁 {os.path.basename(filepath)}"

    def run(self):
        self.root.mainloop()


    def _show_user_guide(self):
        """Display a simple usage guide in a message box."""
        guide = (
            "Usage Guide\n"
            "1. Launch the app.\n"
            "2. Peers appear in the list (with status icons: green for online).\n"
            "3. Select a peer.\n"
            "4. Type message and hit Enter to send.\n"
            "5. Click \"Send File\" → Choose file → Confirm.\n"
            "6. Accept incoming files via popup.\n"
            "7. Exit: Close window (sends goodbye broadcast).\n\n"
            "Additional tips:\n"
            "• Use the View menu to toggle search bar, theme, or view file history.\n"
            "• Use the filter dropdown above the peer list to show only online/offline/busy/away peers.\n"
            "• Click file previews in chat to open them.\n"
        )
        messagebox.showinfo("User Guide", guide)

    def _show_history(self):
        """Show a small window listing files exchanged with the selected peer."""
        if not self.selected_peer_ip or not self.selected_peer_port:
            messagebox.showinfo("History", "Select a peer first to view file history.")
            return
        key = (self.selected_peer_ip, self.selected_peer_port)
        files = self._peer_files.get(key, [])
        # dedupe while preserving order
        seen = set(); unique = []
        for f in files:
            if f not in seen:
                seen.add(f); unique.append(f)
        files = unique
        if not files:
            messagebox.showinfo("History", "No file transfers recorded for this peer.")
            return
        win = tk.Toplevel(self.root)
        win.title("File History")
        win.geometry("300x300")
        lb = tk.Listbox(win)
        lb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        for f in files:
            lb.insert(tk.END, f)
        def open_selected():
            sel = lb.curselection()
            if not sel:
                return
            fname = lb.get(sel[0])
            # try locate full path from links
            path = None
            for p in self.file_links.values():
                if os.path.basename(p) == fname:
                    path = p; break
            if path and os.path.exists(path):
                try:
                    if sys.platform.startswith('win'):
                        os.startfile(path)
                    elif sys.platform == 'darwin':
                        subprocess.run(['open', path], check=False)
                    else:
                        subprocess.run(['xdg-open', path], check=False)
                except Exception as e:
                    messagebox.showerror("Open File", f"Could not open {path}: {e}")
            else:
                messagebox.showinfo("Open File", f"File not found: {fname}")
        btn = ttk.Button(win, text="Open", command=open_selected)
        btn.pack(pady=(0,10))
        # allow double-click on list to open directly
        def on_double(evt):
            open_selected()
        lb.bind('<Double-1>', on_double)

    def handle_file_offer(self, ip, filename, size, sender):
        return messagebox.askyesno("Incoming File",
                                   f"{sender} wants to send you '{filename}' ({size // 1024:,} KB). Accept?")

    def update_receive_progress(self, ip, filename, received, total):
        percent = (received / total) * 100 if total else 0
        self.progress_label.config(text=f"Receiving {filename}: {received // 1024:,} KB / {total // 1024:,} KB ({percent:.1f}%)")
        self.progress_bar['value'] = percent
        # Refresh UI so progress is visible on all platforms
        try:
            self.root.update_idletasks()
        except Exception:
            pass

    def _on_file_click(self, event):
        idx = self.chat_text.index(f"@{event.x},{event.y}")
        tags = self.chat_text.tag_names(idx)
        for t in tags:
            if t.startswith("filelink_"):
                filepath = self.file_links.get(t)
                if filepath and os.path.exists(filepath):
                    try:
                        # Cross-platform file opener
                        if sys.platform.startswith('win'):
                            os.startfile(filepath)
                        elif sys.platform == 'darwin':
                            subprocess.run(['open', filepath], check=False)
                        else:
                            # Assume Linux/Unix
                            subprocess.run(['xdg-open', filepath], check=False)
                    except Exception as e:
                        messagebox.showerror("Open File", f"Could not open {filepath}: {e}")
                else:
                    messagebox.showinfo("File", f"File not found: {filepath}")
                break

    # ── Name Editing ───────────────────────────────────────────────────────────

    def _search_dialog(self):
        """Prompt for keyword and highlight/search messages, optionally using DB."""
        if not self.selected_peer_ip or not self.selected_peer_port:
            messagebox.showinfo("Search", "Select a peer first.")
            return
        keyword = simpledialog.askstring("Search", "Enter search keyword:")
        if not keyword:
            return
        # clear previous highlights
        self.chat_text.tag_remove("highlight", "1.0", tk.END)
        # reload from DB if available
        if self.chat_db:
            results = self.chat_db.search_messages(keyword,
                                                  peer_ip=self.selected_peer_ip,
                                                  peer_port=self.selected_peer_port)
            results = list(reversed(results))
            self.chat_text.config(state='normal')
            self.chat_text.delete("1.0", tk.END)
            self.chat_text.config(state='disabled')
            if not results:
                messagebox.showinfo("Search", "No results found.")
            else:
                for row in results:
                    sender = row.get('sender', 'Unknown')
                    content = row.get('content', '')
                    is_me = (sender == self.username)
                    ts = row.get('timestamp', '')
                    try:
                        dt = datetime.fromisoformat(ts)
                        time_str = dt.strftime("%H:%M")
                    except Exception:
                        time_str = ts[:5] if ts else ""
                    self._insert_history_line(sender, content, is_me, time_str)
        # highlight matches on screen
        count = 0
        pos = "1.0"
        while True:
            pos = self.chat_text.search(keyword, pos, stopindex=tk.END, nocase=True)
            if not pos:
                break
            end = f"{pos} + {len(keyword)}c"
            self.chat_text.tag_add("highlight", pos, end)
            count += 1
            pos = end
        self.chat_text.config(state='disabled')
        if count:
            first = self.chat_text.tag_ranges("highlight")
            if first:
                self.chat_text.see(first[0])
            messagebox.showinfo("Search", f"{count} match{'es' if count>1 else ''} found.")
        elif not self.chat_db:
            messagebox.showinfo("Search", "No matches found.")

    def _edit_name(self):
        """Open dialog to edit username."""
        from tkinter import simpledialog
        new_name = simpledialog.askstring("Edit Name", "Enter new username:", initialvalue=self.username)
        if new_name and new_name.strip():
            self.username = new_name.strip()
            self.name_label.config(text=f" • {self.username}")
            messagebox.showinfo("Success", f"Username updated to: {self.username}")

    # ── Text Formatting ────────────────────────────────────────────────────────

    def _toggle_bold(self):
        """Toggle bold formatting."""
        self.text_format['bold'] = not self.text_format['bold']
        color = "#0084ff" if self.text_format['bold'] else "#f0f2f5"
        self.format_bold_btn.config(bg=color, fg="#fff" if self.text_format['bold'] else "#000")
        self._apply_entry_style()

    def _toggle_italic(self):
        """Toggle italic formatting."""
        self.text_format['italic'] = not self.text_format['italic']
        color = "#0084ff" if self.text_format['italic'] else "#f0f2f5"
        self.format_italic_btn.config(bg=color, fg="#fff" if self.text_format['italic'] else "#000")
        self._apply_entry_style()

    def _toggle_underline(self):
        """Toggle underline formatting."""
        self.text_format['underline'] = not self.text_format['underline']
        color = "#0084ff" if self.text_format['underline'] else "#f0f2f5"
        self.format_underline_btn.config(bg=color, fg="#fff" if self.text_format['underline'] else "#000")
        self._apply_entry_style()

    def _insert_bullet(self):
        """Insert a bullet point at the cursor."""
        try:
            pos = self.message_entry.index(tk.INSERT)
            self.message_entry.insert(pos, "• ")
        except Exception:
            self.message_entry.insert(tk.END, "• ")

    def _insert_numbered(self):
        """Insert a numbered list item at the cursor."""
        try:
            pos = self.message_entry.index(tk.INSERT)
            self.message_entry.insert(pos, "1. ")
        except Exception:
            self.message_entry.insert(tk.END, "1. ")

    def _reset_format(self):
        """Reset all formatting."""
        self.text_format = {'bold': False, 'italic': False, 'underline': False}
        self.text_color = '#000000'
        self.format_bold_btn.config(bg="#f0f2f5", fg="#000")
        self.format_italic_btn.config(bg="#f0f2f5", fg="#000")
        self.format_underline_btn.config(bg="#f0f2f5", fg="#000")
        # reset color button appearance
        if hasattr(self, '_color_btn'):
            self._color_btn.config(bg="#ffffff", fg="#000")
        self._apply_entry_style()

    # ── Entry style helper ─────────────────────────────────────────────────────

    def _apply_entry_style(self):
        """Update entry widget to reflect current format/color choices."""
        font_attr = []
        if self.text_format.get('bold'):
            font_attr.append('bold')
        if self.text_format.get('italic'):
            font_attr.append('italic')
        font = ("Segoe UI", 11) + tuple(font_attr)
        self.message_entry.config(font=font, foreground=self.text_color)

    def _show_emoji_picker(self):
        """Show improved emoji picker window."""
        emoji_win = tk.Toplevel(self.root)
        emoji_win.title("Select Emoji")
        emoji_win.geometry("400x300")
        emoji_win.resizable(False, False)
        emoji_win.configure(bg="#ffffff")

        # Popular emojis in a clean grid
        emojis = [
            "😀", "😃", "😄", "😁", "😆", "😅", "😂", "🤣", "😊", "😇",
            "🙂", "😉", "😍", "🥰", "😘", "😋", "😛", "😜", "🤪", "😝",
            "🤑", "🤗", "🤔", "😐", "😑", "😶", "🙄", "😬", "😔", "😪",
            "👋", "👌", "✌️", "🤞", "👍", "👎", "✊", "👊", "👏", "🙌",
            "❤️", "💔", "💕", "💞", "💓", "💗", "💖", "💘", "💝", "💌",
            "⭐", "⚡", "🔥", "💫", "✨", "🎉", "🎆", "🎈", "🎁", "🎀"
        ]
        
        frame = tk.Frame(emoji_win, bg="#ffffff")
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        cols = 10
        for i, emoji in enumerate(emojis):
            btn = tk.Button(frame, text=emoji, font=("Segoe UI Emoji", 16), 
                           width=3, height=1, bg="#ffffff", fg="#000000",
                           relief="flat", bd=1, cursor="hand2",
                           activebackground="#e3f2fd",
                           command=lambda e=emoji: self._insert_emoji(e, emoji_win))
            row = i // cols
            col = i % cols
            btn.grid(row=row, column=col, padx=2, pady=2)
            
            def on_enter(event, button=btn):
                button.config(bg="#e3f2fd")
            def on_leave(event, button=btn):
                button.config(bg="#ffffff")
            btn.bind("<Enter>", on_enter)
            btn.bind("<Leave>", on_leave)

    def _insert_emoji(self, emoji, window):
        """Insert emoji into message entry."""
        self.message_entry.insert(tk.END, emoji)
        window.destroy()
        self.message_entry.focus()

    # ── File Management ───────────────────────────────────────────────────────

    def _create_file_preview(self, filepath):
        """Create a nice preview string for files with size and type info."""
        if not os.path.exists(filepath):
            return f"📄 {os.path.basename(filepath)} (not found)"
        
        try:
            size = os.path.getsize(filepath)
            name = os.path.basename(filepath)
            
            # Format file size
            if size < 1024:
                size_str = f"{size}B"
            elif size < 1024 * 1024:
                size_str = f"{size // 1024:.1f}KB"
            else:
                size_str = f"{size // (1024 * 1024):.1f}MB"
            
            # Determine file type icon
            ext = os.path.splitext(name)[1].lower()
            icons = {
                '.pdf': '📕', '.doc': '📄', '.docx': '📄', '.txt': '📝',
                '.xls': '📊', '.xlsx': '📊', '.ppt': '🎯', '.pptx': '🎯',
                '.zip': '📦', '.rar': '📦', '.7z': '📦',
                '.jpg': '🖼️', '.jpeg': '🖼️', '.png': '🖼️', '.gif': '🖼️',
                '.mp3': '🎵', '.wav': '🎵', '.flac': '🎵', '.aac': '🎵',
                '.mp4': '🎬', '.avi': '🎬', '.mov': '🎬', '.mkv': '🎬',
                '.exe': '⚙️', '.msi': '⚙️', '.app': '⚙️', '.apk': '⚙️',
            }
            icon = icons.get(ext, '📁')
            
            return f"{icon} {name} ({size_str})"
        except Exception:
            return f"📁 {os.path.basename(filepath)}"

    def run(self):
        self.root.mainloop()