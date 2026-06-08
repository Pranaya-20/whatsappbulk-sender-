import os
import sys
import time
import json
import threading
import subprocess
import base64
import io
import re
import pandas as pd
import requests
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk
from PIL import Image

# Initialize customtkinter settings
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue") # Dark blue accent, matches the cyberpunk dark theme

class WhatsAppSenderApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("WhatsApp Bulk Sender")
        self.geometry("1150x750")
        self.minsize(1050, 680)

        # Environment & Subprocess Management variables
        self.node_process = None
        self.server_status = "disconnected" # "disconnected", "connecting", "qr", "connected"
        self.server_api_url = "http://localhost:3000"
        
        # Campaign execution variables
        self.df = None
        self.campaign_thread = None
        self.campaign_running = False
        self.campaign_paused = False
        
        self.sent_count = 0
        self.failed_count = 0
        self.total_count = 0
        self.current_index = 0
        self.campaign_logs = [] # Stores log dicts for Excel export

        # Set up window closing handler
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Build UI Elements
        self.setup_layout()
        
        # Start monitoring the Node server status
        self.after(1000, self.monitor_server_status)
        
        # Automatically launch Node service
        self.start_node_service()

    def setup_layout(self):
        # Configure Grid Layout (1 row, 2 columns: Sidebar & Main Area)
        self.grid_columnconfigure(0, weight=0, minsize=300) # Sidebar
        self.grid_columnconfigure(1, weight=1)              # Main content
        self.grid_rowconfigure(0, weight=1)

        # ---------------- SIDEBAR FRAME ----------------
        self.sidebar = ctk.CTkFrame(self, corner_radius=0, width=300, fg_color=("#f1f5f9", "#10121d"))
        self.sidebar.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.sidebar.grid_rowconfigure(7, weight=1) # Push bottom content

        # Sidebar Title
        self.logo_label = ctk.CTkLabel(
            self.sidebar, 
            text="WhatsApp Bulk", 
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color="#4f46e5" # WhatsApp Green
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(25, 5), sticky="w")
        
        self.sub_logo_label = ctk.CTkLabel(
            self.sidebar,
            text="Campaign Manager & Sender",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="normal"),
            text_color=("#64748b", "#94a3b8")
        )
        self.sub_logo_label.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="w")

        # Separator line
        self.sep = ctk.CTkFrame(self.sidebar, height=2, fg_color=("#cbd5e1", "#242938"))
        self.sep.grid(row=2, column=0, sticky="ew", padx=15, pady=5)

        # Connection Header
        self.conn_header = ctk.CTkLabel(
            self.sidebar,
            text="WHATSAPP CONNECTION",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=("#64748b", "#94a3b8")
        )
        self.conn_header.grid(row=3, column=0, padx=20, pady=(15, 5), sticky="w")

        # Connection status indicator and label inside a horizontal frame
        self.status_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.status_frame.grid(row=4, column=0, padx=20, pady=5, sticky="ew")
        
        self.status_dot = ctk.CTkLabel(
            self.status_frame,
            text="●",
            font=ctk.CTkFont(size=18),
            text_color=("#f43f5e", "#f43f5e") # Start red
        )
        self.status_dot.pack(side="left", padx=(0, 8))
        
        self.status_lbl = ctk.CTkLabel(
            self.status_frame,
            text="Disconnected",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color=("#0f172a", "#f8fafc")
        )
        self.status_lbl.pack(side="left")

        # QR Code Frame Container (for holding the dynamically generated QR code)
        self.qr_container = ctk.CTkFrame(self.sidebar, fg_color="#0f172a", width=250, height=250, corner_radius=8)
        self.qr_container.grid(row=5, column=0, padx=25, pady=15)
        self.qr_container.grid_propagate(False)
        
        self.qr_label = ctk.CTkLabel(
            self.qr_container, 
            text="Start service to sync WhatsApp", 
            text_color=("#64748b", "#94a3b8"),
            wraplength=200,
            font=ctk.CTkFont(size=13)
        )
        self.qr_label.grid(row=0, column=0, sticky="nsew", padx=25, pady=25)
        self.qr_container.grid_rowconfigure(0, weight=1)
        self.qr_container.grid_columnconfigure(0, weight=1)

        # Connection Action Buttons
        self.btn_logout = ctk.CTkButton(
            self.sidebar,
            text="Reset WhatsApp Session",
            fg_color=("#cbd5e1", "#242938"),
            hover_color="#94a3b8",
            text_color="#ffffff",
            height=32,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.logout_whatsapp
        )
        self.btn_logout.grid(row=6, column=0, padx=20, pady=10, sticky="ew")

        # Appearance Mode Selector
        self.appearance_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.appearance_frame.grid(row=7, column=0, padx=20, pady=10, sticky="ew")
        
        self.lbl_appearance = ctk.CTkLabel(
            self.appearance_frame,
            text="Theme Mode:",
            text_color=("#64748b", "#94a3b8"),
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.lbl_appearance.pack(side="left", padx=(0, 10))
        
        self.combo_appearance = ctk.CTkOptionMenu(
            self.appearance_frame,
            values=["Light", "Dark"],
            width=100,
            command=self.change_appearance_mode,
            fg_color=("#e2e8f0", "#31384f"),
            button_color=("#cbd5e1", "#434c6d"),
            button_hover_color=("#cbd5e1", "#31384f"),
            text_color=("#0f172a", "#f8fafc")
        )
        self.combo_appearance.pack(side="right")
        self.combo_appearance.set("Light" if ctk.get_appearance_mode() == "Light" else "Dark")

        # Bottom Service controls
        self.service_controls = ctk.CTkFrame(self.sidebar, fg_color=("#ffffff", "#161925"), corner_radius=8)
        self.service_controls.grid(row=8, column=0, padx=15, pady=20, sticky="ew")
        
        self.service_lbl = ctk.CTkLabel(
            self.service_controls,
            text="Local Node Service Status: Inactive",
            text_color=("#64748b", "#94a3b8"),
            font=ctk.CTkFont(size=13)
        )
        self.service_lbl.pack(fill="x", padx=10, pady=(8, 4))
        
        self.btn_restart_service = ctk.CTkButton(
            self.service_controls,
            text="Restart Node Service",
            fg_color=("#0d9488", "#8b5cf6"),
            hover_color=("#0f766e", "#7c3aed"),
            text_color="#ffffff",
            height=28,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.start_node_service
        )
        self.btn_restart_service.pack(fill="x", padx=10, pady=(4, 8))

        # ---------------- MAIN CONTENT AREA ----------------
        self.main_container = ctk.CTkFrame(self, fg_color="#0f172a", corner_radius=0)
        self.main_container.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)
        
        # Grid inside main container
        self.main_container.grid_rowconfigure(0, weight=1)
        self.main_container.grid_columnconfigure(0, weight=1)

        # Tabview for organizing configuration vs execution
        self.tabview = ctk.CTkTabview(
            self.main_container, 
            fg_color="#0f172a", 
            segmented_button_selected_color=("#4f46e5", "#6366f1"), 
            segmented_button_selected_hover_color=("#4338ca", "#4f46e5"),
            segmented_button_unselected_color=("#ffffff", "#161925"),
            segmented_button_unselected_hover_color=("#e2e8f0", "#242938"),
            text_color=("#0f172a", "#f8fafc")
        )
        self.tabview.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        
        self.tab_setup = self.tabview.add("1. Campaign Setup")
        self.tab_dashboard = self.tabview.add("2. Dashboard & Progress")

        # Populate tabs
        self.build_setup_tab()
        self.build_dashboard_tab()

    def build_setup_tab(self):
        # Configure columns inside tab setup
        self.tab_setup.grid_columnconfigure(0, weight=3) # Left column: File inputs & message template
        self.tab_setup.grid_columnconfigure(1, weight=2) # Right column: Settings & limits
        self.tab_setup.grid_rowconfigure(0, weight=1)

        # LEFT SCROLLABLE CONTAINER
        left_scroll = ctk.CTkScrollableFrame(self.tab_setup, fg_color="transparent")
        left_scroll.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=0)
        left_scroll.grid_columnconfigure(0, weight=1)

        # 1. DATA SOURCE PANEL
        self.data_panel = ctk.CTkFrame(left_scroll, fg_color=("#ffffff", "#161925"), corner_radius=8)
        self.data_panel.grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 15))
        
        self.data_panel_header = ctk.CTkLabel(
            self.data_panel, 
            text="1. Excel Contact Source", 
            font=ctk.CTkFont(size=16, weight="bold"), 
            text_color="#4f46e5"
        )
        self.data_panel_header.pack(anchor="w", padx=15, pady=(12, 8))
        
        self.excel_pick_frame = ctk.CTkFrame(self.data_panel, fg_color="transparent")
        self.excel_pick_frame.pack(fill="x", padx=15, pady=(0, 8))
        
        self.entry_excel_path = ctk.CTkEntry(
            self.excel_pick_frame, 
            placeholder_text="No Excel sheet loaded", 
            fg_color=("#ffffff", "#161925"),
            border_color=("#cbd5e1", "#242938"),
            text_color=("#0f172a", "#f8fafc")
        )
        self.entry_excel_path.pack(side="left", fill="x", expand=True, padx=(0, 10))
        
        self.btn_browse_excel = ctk.CTkButton(
            self.excel_pick_frame, 
            text="Browse File", 
            width=100,
            command=self.browse_excel_file
        )
        self.btn_browse_excel.pack(side="right")

        self.chk_no_header = ctk.CTkCheckBox(
            self.data_panel,
            text="Excel sheet has NO header row (first row is data)",
            font=ctk.CTkFont(size=13),
            text_color=("#64748b", "#94a3b8"),
            command=self.on_no_header_changed
        )
        self.chk_no_header.pack(anchor="w", padx=15, pady=(0, 6))

        # Column selectors (visible once loaded)
        self.col_select_frame = ctk.CTkFrame(self.data_panel, fg_color="transparent")
        
        self.lbl_phone_col = ctk.CTkLabel(self.col_select_frame, text="Phone Column:", text_color=("#64748b", "#94a3b8"), font=ctk.CTkFont(size=13))
        self.lbl_phone_col.grid(row=0, column=0, sticky="w", padx=(0, 10), pady=4)
        
        self.combo_phone_col = ctk.CTkOptionMenu(self.col_select_frame, values=["- Select Column -"], width=130)
        self.combo_phone_col.grid(row=0, column=1, sticky="w", pady=4)

        self.lbl_name_col = ctk.CTkLabel(self.col_select_frame, text="Name Column:", text_color=("#64748b", "#94a3b8"), font=ctk.CTkFont(size=13))
        self.lbl_name_col.grid(row=0, column=2, sticky="w", padx=(20, 10), pady=4)
        
        self.combo_name_col = ctk.CTkOptionMenu(self.col_select_frame, values=["- Select Column -"], width=130)
        self.combo_name_col.grid(row=0, column=3, sticky="w", pady=4)
        
        self.col_select_frame.pack(fill="x", padx=15, pady=(0, 8))
        self.col_select_frame.pack_forget() # Hide initially

        self.lbl_sheet_info = ctk.CTkLabel(
            self.data_panel, 
            text="Supports .xlsx and .xls formats. Please include country codes (e.g., 919876543210).",
            font=ctk.CTkFont(size=13), 
            text_color=("#64748b", "#94a3b8"),
            anchor="w"
        )
        self.lbl_sheet_info.pack(fill="x", padx=15, pady=(4, 12))

        # 2. MESSAGE TEMPLATE PANEL
        self.msg_panel = ctk.CTkFrame(left_scroll, fg_color=("#ffffff", "#161925"), corner_radius=8)
        self.msg_panel.grid(row=1, column=0, sticky="ew", padx=0, pady=(0, 15))
        
        self.msg_panel_header = ctk.CTkLabel(
            self.msg_panel, 
            text="2. Message Template", 
            font=ctk.CTkFont(size=16, weight="bold"), 
            text_color="#4f46e5"
        )
        self.msg_panel_header.pack(anchor="w", padx=15, pady=(12, 5))
        
        self.lbl_variables = ctk.CTkLabel(
            self.msg_panel,
            text="Available placeholders: {Name}, {Phone} (dynamic values from Excel headers)",
            font=ctk.CTkFont(size=13, slant="italic"),
            text_color=("#64748b", "#94a3b8"),
            anchor="w"
        )
        self.lbl_variables.pack(fill="x", padx=15, pady=(0, 8))

        # Message body text box
        self.txt_message = ctk.CTkTextbox(
            self.msg_panel, 
            height=180, 
            fg_color=("#ffffff", "#161925"), 
            border_color=("#cbd5e1", "#242938"),
            text_color=("#0f172a", "#f8fafc"),
            font=ctk.CTkFont(family="Consolas", size=13)
        )
        self.txt_message.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        self.txt_message.insert("0.0", "Hello {Name},\n\nWe are pleased to send you this notification. Please find details attached.\n\nBest regards,\nMy Business")

        # 3. UNIFORM MEDIA ATTACHMENTS PANEL
        self.media_panel = ctk.CTkFrame(left_scroll, fg_color=("#ffffff", "#161925"), corner_radius=8)
        self.media_panel.grid(row=2, column=0, sticky="ew", padx=0, pady=(0, 10))
        
        self.media_panel_header = ctk.CTkLabel(
            self.media_panel, 
            text="3. Uniform Media Attachments", 
            font=ctk.CTkFont(size=16, weight="bold"), 
            text_color="#4f46e5"
        )
        self.media_panel_header.pack(anchor="w", padx=15, pady=(12, 8))

        # Image checkbox & file picker
        self.image_pick_frame = ctk.CTkFrame(self.media_panel, fg_color="transparent")
        self.image_pick_frame.pack(fill="x", padx=15, pady=5)
        
        self.check_image = ctk.CTkCheckBox(
            self.image_pick_frame, 
            text="Attach PNG Image", 
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.toggle_media_fields
        )
        self.check_image.pack(anchor="w", pady=(0, 4))
        
        self.image_select_inner = ctk.CTkFrame(self.image_pick_frame, fg_color="transparent")
        self.entry_image_path = ctk.CTkEntry(
            self.image_select_inner, 
            placeholder_text="No PNG selected", 
            fg_color=("#ffffff", "#161925"),
            border_color=("#cbd5e1", "#242938")
        )
        self.entry_image_path.pack(side="left", fill="x", expand=True, padx=(0, 10))
        
        self.btn_browse_image = ctk.CTkButton(
            self.image_select_inner, 
            text="Select PNG", 
            width=100,
            command=lambda: self.browse_media_file("PNG", self.entry_image_path, [("PNG Images", "*.png")]),
            state="disabled"
        )
        self.btn_browse_image.pack(side="right")
        self.image_select_inner.pack(fill="x")

        # Separator inside media panel
        self.media_sep = ctk.CTkFrame(self.media_panel, height=1, fg_color=("#cbd5e1", "#242938"))
        self.media_sep.pack(fill="x", padx=15, pady=10)

        # PDF checkbox & file picker
        self.pdf_pick_frame = ctk.CTkFrame(self.media_panel, fg_color="transparent")
        self.pdf_pick_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        self.check_pdf = ctk.CTkCheckBox(
            self.pdf_pick_frame, 
            text="Attach PDF Document", 
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.toggle_media_fields
        )
        self.check_pdf.pack(anchor="w", pady=(0, 4))
        
        self.pdf_select_inner = ctk.CTkFrame(self.pdf_pick_frame, fg_color="transparent")
        self.entry_pdf_path = ctk.CTkEntry(
            self.pdf_select_inner, 
            placeholder_text="No PDF selected", 
            fg_color=("#ffffff", "#161925"),
            border_color=("#cbd5e1", "#242938")
        )
        self.entry_pdf_path.pack(side="left", fill="x", expand=True, padx=(0, 10))
        
        self.btn_browse_pdf = ctk.CTkButton(
            self.pdf_select_inner, 
            text="Select PDF", 
            width=100,
            command=lambda: self.browse_media_file("PDF", self.entry_pdf_path, [("PDF Documents", "*.pdf")]),
            state="disabled"
        )
        self.btn_browse_pdf.pack(side="right")
        self.pdf_select_inner.pack(fill="x")

        # RIGHT CONFIGURATION SIDEBAR
        right_panel = ctk.CTkFrame(self.tab_setup, fg_color=("#ffffff", "#161925"), corner_radius=8)
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0), pady=0)
        right_panel.grid_columnconfigure(0, weight=1)

        self.config_header = ctk.CTkLabel(
            right_panel, 
            text="Campaign Throttle Settings", 
            font=ctk.CTkFont(size=15, weight="bold"), 
            text_color="#4f46e5"
        )
        self.config_header.grid(row=0, column=0, sticky="w", padx=15, pady=(15, 10))

        self.config_info_lbl = ctk.CTkLabel(
            right_panel,
            text="Adjust rates to comply with WhatsApp terms. Randomized message intervals are highly recommended to prevent bans.",
            font=ctk.CTkFont(size=13),
            text_color=("#64748b", "#94a3b8"),
            wraplength=280,
            justify="left"
        )
        self.config_info_lbl.grid(row=1, column=0, sticky="w", padx=15, pady=(0, 15))

        # Grid-based settings sliders
        settings_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
        settings_frame.grid(row=2, column=0, sticky="ew", padx=15, pady=5)
        settings_frame.grid_columnconfigure(0, weight=1)

        # 1. Min message delay slider
        self.lbl_min_delay = ctk.CTkLabel(settings_frame, text="Min Delay between messages: 12s", font=ctk.CTkFont(size=13))
        self.lbl_min_delay.pack(anchor="w", pady=(8, 2))
        self.slider_min_delay = ctk.CTkSlider(settings_frame, from_=1, to=30, number_of_steps=29, command=self.update_delay_labels)
        self.slider_min_delay.set(12)
        self.slider_min_delay.pack(fill="x", pady=(0, 8))

        # 2. Max message delay slider
        self.lbl_max_delay = ctk.CTkLabel(settings_frame, text="Max Delay between messages: 25s", font=ctk.CTkFont(size=13))
        self.lbl_max_delay.pack(anchor="w", pady=(8, 2))
        self.slider_max_delay = ctk.CTkSlider(settings_frame, from_=1, to=60, number_of_steps=59, command=self.update_delay_labels)
        self.slider_max_delay.set(25)
        self.slider_max_delay.pack(fill="x", pady=(0, 8))

        # 3. Batch size
        self.lbl_batch_size = ctk.CTkLabel(settings_frame, text="Batch size (cooldown trigger): 15 contacts", font=ctk.CTkFont(size=13))
        self.lbl_batch_size.pack(anchor="w", pady=(8, 2))
        self.slider_batch_size = ctk.CTkSlider(settings_frame, from_=5, to=200, number_of_steps=39, command=self.update_delay_labels)
        self.slider_batch_size.set(15)
        self.slider_batch_size.pack(fill="x", pady=(0, 8))

        # 4. Batch cooldown
        self.lbl_batch_cooldown = ctk.CTkLabel(settings_frame, text="Cooldown duration: 90s", font=ctk.CTkFont(size=13))
        self.lbl_batch_cooldown.pack(anchor="w", pady=(8, 2))
        self.slider_batch_cooldown = ctk.CTkSlider(settings_frame, from_=10, to=600, number_of_steps=59, command=self.update_delay_labels)
        self.slider_batch_cooldown.set(90)
        self.slider_batch_cooldown.pack(fill="x", pady=(0, 8))

        # 5. Anti-ban check & Safety warning
        self.chk_antiban = ctk.CTkCheckBox(
            settings_frame,
            text="Enable Anti-Ban (Unique Hashes & Spintax)",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#4f46e5", "#6366f1")
        )
        self.chk_antiban.select()
        self.chk_antiban.pack(anchor="w", pady=(10, 4))

        self.lbl_safety_warning = ctk.CTkLabel(
            settings_frame,
            text="⚠️ Anti-Spam warning: For lists over 50 numbers, keep random delays above 12-25 seconds and avoid identical message texts.",
            font=ctk.CTkFont(size=11, slant="italic"),
            text_color=("#e11d48", "#fb7185"),
            wraplength=280,
            justify="left"
        )
        self.lbl_safety_warning.pack(anchor="w", pady=(2, 6))

        # Quick validation button
        self.btn_check_setup = ctk.CTkButton(
            right_panel,
            text="Validate Campaign Config",
            fg_color=("#4f46e5", "#6366f1"),
            hover_color=("#4338ca", "#4f46e5"),
            text_color="#ffffff",
            font=ctk.CTkFont(weight="bold"),
            command=self.validate_campaign_setup
        )
        self.btn_check_setup.grid(row=3, column=0, sticky="ew", padx=15, pady=20)

    def build_dashboard_tab(self):
        # Configure columns inside tab dashboard
        self.tab_dashboard.grid_columnconfigure(0, weight=1)
        self.tab_dashboard.grid_rowconfigure(2, weight=1) # Log table takes remaining space

        # Row 0: Controls and Action Panel
        controls_panel = ctk.CTkFrame(self.tab_dashboard, fg_color=("#ffffff", "#161925"), corner_radius=8)
        controls_panel.grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 10))
        
        self.btn_start_campaign = ctk.CTkButton(
            controls_panel, 
            text="▶ Start Campaign", 
            fg_color=("#4f46e5", "#6366f1"), 
            hover_color=("#4338ca", "#4f46e5"),
            width=160, 
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.start_campaign
        )
        self.btn_start_campaign.pack(side="left", padx=15, pady=12)

        self.btn_pause_campaign = ctk.CTkButton(
            controls_panel, 
            text="⏸ Pause", 
            fg_color=("#cbd5e1", "#242938"), 
            hover_color="#94a3b8",
            width=100, 
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.pause_campaign,
            state="disabled"
        )
        self.btn_pause_campaign.pack(side="left", padx=5, pady=12)

        self.btn_stop_campaign = ctk.CTkButton(
            controls_panel, 
            text="⏹ Stop", 
            fg_color="#991b1b", 
            hover_color="#b91c1c",
            width=100, 
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.stop_campaign,
            state="disabled"
        )
        self.btn_stop_campaign.pack(side="left", padx=5, pady=12)
        
        self.btn_export_logs = ctk.CTkButton(
            controls_panel,
            text="📥 Export Status Logs",
            fg_color=("#f1f5f9", "#10121d"),
            hover_color=("#e2e8f0", "#242938"),
            border_color=("#4f46e5", "#6366f1"),
            border_width=1,
            width=160,
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.export_logs,
            state="disabled"
        )
        self.btn_export_logs.pack(side="right", padx=15, pady=12)

        # Row 1: Metrics summary boxes and Progress Bar
        metrics_panel = ctk.CTkFrame(self.tab_dashboard, fg_color="transparent")
        metrics_panel.grid(row=1, column=0, sticky="ew", padx=0, pady=(0, 10))
        metrics_panel.grid_columnconfigure((0, 1, 2, 3), weight=1)

        # Metric Box 1: Total
        self.box_total = ctk.CTkFrame(metrics_panel, fg_color=("#ffffff", "#161925"), corner_radius=6, height=70)
        self.box_total.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self.box_total.pack_propagate(False)
        self.lbl_box_total_title = ctk.CTkLabel(self.box_total, text="TOTAL CONTACTS", font=ctk.CTkFont(size=13, weight="bold"), text_color=("#64748b", "#94a3b8"))
        self.lbl_box_total_title.pack(anchor="w", padx=12, pady=(8, 2))
        self.lbl_total_val = ctk.CTkLabel(self.box_total, text="0", font=ctk.CTkFont(size=24, weight="bold"), text_color=("#0f172a", "#f8fafc"))
        self.lbl_total_val.pack(anchor="w", padx=12)

        # Metric Box 2: Sent
        self.box_sent = ctk.CTkFrame(metrics_panel, fg_color=("#ffffff", "#161925"), corner_radius=6, height=70)
        self.box_sent.grid(row=0, column=1, sticky="ew", padx=5)
        self.box_sent.pack_propagate(False)
        self.lbl_box_sent_title = ctk.CTkLabel(self.box_sent, text="SENT SUCCESSFULLY", font=ctk.CTkFont(size=13, weight="bold"), text_color=("#64748b", "#94a3b8"))
        self.lbl_box_sent_title.pack(anchor="w", padx=12, pady=(8, 2))
        self.lbl_sent_val = ctk.CTkLabel(self.box_sent, text="0", font=ctk.CTkFont(size=24, weight="bold"), text_color=("#10b981", "#10b981")) # Green
        self.lbl_sent_val.pack(anchor="w", padx=12)

        # Metric Box 3: Failed
        self.box_failed = ctk.CTkFrame(metrics_panel, fg_color=("#ffffff", "#161925"), corner_radius=6, height=70)
        self.box_failed.grid(row=0, column=2, sticky="ew", padx=5)
        self.box_failed.pack_propagate(False)
        self.lbl_box_failed_title = ctk.CTkLabel(self.box_failed, text="FAILED DELIVERIES", font=ctk.CTkFont(size=13, weight="bold"), text_color=("#64748b", "#94a3b8"))
        self.lbl_box_failed_title.pack(anchor="w", padx=12, pady=(8, 2))
        self.lbl_failed_val = ctk.CTkLabel(self.box_failed, text="0", font=ctk.CTkFont(size=24, weight="bold"), text_color=("#f43f5e", "#f43f5e")) # Red
        self.lbl_failed_val.pack(anchor="w", padx=12)

        # Metric Box 4: Progress %
        self.box_progress = ctk.CTkFrame(metrics_panel, fg_color=("#ffffff", "#161925"), corner_radius=6, height=70)
        self.box_progress.grid(row=0, column=3, sticky="ew", padx=(5, 0))
        self.box_progress.pack_propagate(False)
        self.lbl_box_prog_title = ctk.CTkLabel(self.box_progress, text="COMPLETED PROGRESS", font=ctk.CTkFont(size=13, weight="bold"), text_color=("#64748b", "#94a3b8"))
        self.lbl_box_prog_title.pack(anchor="w", padx=12, pady=(8, 2))
        self.lbl_progress_val = ctk.CTkLabel(self.box_progress, text="0%", font=ctk.CTkFont(size=24, weight="bold"), text_color="#3b82f6") # Blue
        self.lbl_progress_val.pack(anchor="w", padx=12)

        # Progress bar panel
        prog_bar_panel = ctk.CTkFrame(self.tab_dashboard, fg_color=("#ffffff", "#161925"), corner_radius=8)
        prog_bar_panel.grid(row=2, column=0, sticky="ew", padx=0, pady=(0, 10))
        
        self.prog_lbl_frame = ctk.CTkFrame(prog_bar_panel, fg_color="transparent")
        self.prog_lbl_frame.pack(fill="x", padx=15, pady=(8, 4))
        
        self.lbl_progress_text = ctk.CTkLabel(self.prog_lbl_frame, text="Ready to start campaign.", font=ctk.CTkFont(size=13, weight="bold"), text_color=("#0f172a", "#f8fafc"))
        self.lbl_progress_text.pack(side="left")
        
        self.lbl_time_elapsed = ctk.CTkLabel(self.prog_lbl_frame, text="Time Elapsed: 00:00:00", font=ctk.CTkFont(size=13), text_color=("#64748b", "#94a3b8"))
        self.lbl_time_elapsed.pack(side="right")
        
        self.progress_bar = ctk.CTkProgressBar(prog_bar_panel, progress_color=("#4f46e5", "#6366f1"), fg_color=("#e2e8f0", "#31384f"))
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=15, pady=(0, 12))

        # Row 3: Styled Treeview for Contact logs
        log_frame = ctk.CTkFrame(self.tab_dashboard, fg_color=("#ffffff", "#161925"), corner_radius=8)
        log_frame.grid(row=3, column=0, sticky="nsew", padx=0, pady=0)
        self.tab_dashboard.grid_rowconfigure(3, weight=1) # Grid expansion

        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(1, weight=1)

        self.table_lbl = ctk.CTkLabel(
            log_frame, 
            text="CAMPAIGN RECIPIENT LOGS", 
            font=ctk.CTkFont(size=13, weight="bold"), 
            text_color=("#64748b", "#94a3b8")
        )
        self.table_lbl.grid(row=0, column=0, sticky="w", padx=15, pady=(10, 5))

        # Treeview setup & custom styling to match dark theme
        self.tree_style = ttk.Style()
        self.tree_style.theme_use("clam")
        self.tree_style.configure(
            "Treeview",
            background=("#ffffff", "#161925"),
            foreground=("#0f172a", "#f8fafc"),
            rowheight=26,
            fieldbackground=("#ffffff", "#161925"),
            bordercolor=("#e2e8f0", "#242938"),
            borderwidth=0
        )
        self.tree_style.map(
            "Treeview", 
            background=[("selected", "#4f46e5")], 
            foreground=[("selected", "#ffffff")]
        )
        self.tree_style.configure(
            "Treeview.Heading",
            background="#0f172a",
            foreground=("#64748b", "#94a3b8"),
            relief="flat",
            font=("Segoe UI", 10, "bold")
        )
        self.tree_style.map(
            "Treeview.Heading",
            background=[("active", "#ffffff")]
        )

        columns = ("#", "Name", "Phone", "Status", "Sent Time", "Error details")
        self.tree = ttk.Treeview(log_frame, columns=columns, show="headings", style="Treeview")
        
        self.tree.heading("#", text="#")
        self.tree.heading("Name", text="Name")
        self.tree.heading("Phone", text="Phone")
        self.tree.heading("Status", text="Status")
        self.tree.heading("Sent Time", text="Sent Time")
        self.tree.heading("Error details", text="Error Details")

        self.tree.column("#", width=40, anchor="center")
        self.tree.column("Name", width=150, anchor="w")
        self.tree.column("Phone", width=120, anchor="center")
        self.tree.column("Status", width=100, anchor="center")
        self.tree.column("Sent Time", width=140, anchor="center")
        self.tree.column("Error details", width=300, anchor="w")

        # Scrollbar for treeview
        self.tree_scroll = ctk.CTkScrollbar(log_frame, orientation="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.tree_scroll.set)
        
        self.tree.grid(row=1, column=0, sticky="nsew", padx=(15, 0), pady=(0, 15))
        self.tree_scroll.grid(row=1, column=1, sticky="ns", padx=(0, 15), pady=(0, 15))

    # Helper method to toggle Image & PDF path fields
    def toggle_media_fields(self):
        if self.check_image.get():
            self.btn_browse_image.configure(state="normal")
        else:
            self.btn_browse_image.configure(state="disabled")
            self.entry_image_path.delete(0, "end")

        if self.check_pdf.get():
            self.btn_browse_pdf.configure(state="normal")
        else:
            self.btn_browse_pdf.configure(state="disabled")
            self.entry_pdf_path.delete(0, "end")

    def parse_spintax(self, text):
        # Recursively parse spintax groups like {Hello|Hi|Hey}
        pattern = re.compile(r'\{([^{}]*?\|[^{}]*?)\}')
        import random
        while True:
            match = pattern.search(text)
            if not match:
                break
            options = match.group(1).split('|')
            selected = random.choice(options).strip()
            text = text[:match.start()] + selected + text[match.end():]
        return text

    # Helper to update UI labels dynamically based on sliders
    def update_delay_labels(self, _=None):
        min_val = int(self.slider_min_delay.get())
        max_val = int(self.slider_max_delay.get())
        batch_size = int(self.slider_batch_size.get())
        cooldown = int(self.slider_batch_cooldown.get())

        # Keep min delay <= max delay
        if min_val > max_val:
            self.slider_max_delay.set(min_val)
            max_val = min_val

        self.lbl_min_delay.configure(text=f"Min Delay between messages: {min_val}s")
        self.lbl_max_delay.configure(text=f"Max Delay between messages: {max_val}s")
        self.lbl_batch_size.configure(text=f"Batch size (cooldown trigger): {batch_size} contacts")
        self.lbl_batch_cooldown.configure(text=f"Cooldown duration: {cooldown}s")

    # File dialog handlers
    def browse_excel_file(self):
        file_path = filedialog.askopenfilename(
            title="Select Excel File",
            filetypes=[("Excel Files", "*.xlsx *.xls")]
        )
        if file_path:
            self.entry_excel_path.delete(0, "end")
            self.entry_excel_path.insert(0, file_path)
            
            # Auto-detect if it has no header row
            try:
                df_temp = pd.read_excel(file_path)
                has_no_header = False
                for col in df_temp.columns:
                    col_str = str(col).strip()
                    # Pattern for a typical phone number value (all digits, 9-15 chars)
                    if re.match(r"^\d{9,15}$", col_str):
                        has_no_header = True
                        break
                
                if has_no_header:
                    self.chk_no_header.select()
                else:
                    self.chk_no_header.deselect()
            except Exception as e:
                print(f"Header auto-detect failed: {e}")
                self.chk_no_header.deselect()

            self.load_excel_data(file_path)

    def on_no_header_changed(self):
        file_path = self.entry_excel_path.get()
        if file_path and os.path.exists(file_path):
            self.load_excel_data(file_path)

    def browse_media_file(self, media_type, entry_widget, filetypes):
        file_path = filedialog.askopenfilename(
            title=f"Select {media_type} File",
            filetypes=filetypes
        )
        if file_path:
            entry_widget.delete(0, "end")
            entry_widget.insert(0, file_path)

    def load_excel_data(self, file_path):
        try:
            # Check if user flagged it as NO header row
            if self.chk_no_header.get() == 1:
                self.df = pd.read_excel(file_path, header=None)
                # Auto-generate column names A, B, C...
                columns = []
                for i in range(len(self.df.columns)):
                    col_letter = chr(65 + (i % 26))
                    if i >= 26:
                        col_letter = chr(65 + (i // 26) - 1) + col_letter
                    columns.append(f"Column {col_letter}")
                self.df.columns = columns
            else:
                self.df = pd.read_excel(file_path)
                self.df.columns = self.df.columns.astype(str)
                columns = list(self.df.columns)
            
            # Show column selectors
            self.col_select_frame.pack(fill="x", padx=15, pady=(0, 8))
            
            # Update comboboxes
            self.combo_phone_col.configure(values=columns)
            self.combo_name_col.configure(values=columns)
            
            # Auto-detect headers matching common naming conventions
            phone_match = [c for c in columns if re.search(r"phone|mobile|num|contact", c, re.IGNORECASE)]
            name_match = [c for c in columns if re.search(r"name|fullname|first", c, re.IGNORECASE)]
            
            if phone_match:
                self.combo_phone_col.set(phone_match[0])
            else:
                self.combo_phone_col.set(columns[0])
                
            if name_match:
                self.combo_name_col.set(name_match[0])
            else:
                # Fallback: if we have more than 1 column, default Name to Column B (columns[1])
                if len(columns) > 1:
                    self.combo_name_col.set(columns[1])
                else:
                    self.combo_name_col.set(columns[0])

            self.lbl_sheet_info.configure(
                text=f"Loaded successfully! {len(self.df)} rows found.",
                text_color=("#10b981", "#10b981")
            )
            
            # Update variable guide
            placeholders = ", ".join([f"{{{col}}}" for col in columns])
            self.lbl_variables.configure(
                text=f"Available placeholders: {placeholders}",
                text_color=("#64748b", "#94a3b8")
            )

            # Update metrics view
            self.lbl_total_val.configure(text=str(len(self.df)))
            self.total_count = len(self.df)
            
            # Populate logs table with pending rows
            self.reset_treeview()

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load Excel sheet:\n{str(e)}")
            self.lbl_sheet_info.configure(text="Failed to load file.", text_color=("#f43f5e", "#f43f5e"))
            self.col_select_frame.pack_forget()

    def reset_treeview(self):
        # Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)

        if self.df is None:
            return

        phone_col = self.combo_phone_col.get()
        name_col = self.combo_name_col.get()

        for idx, row in self.df.iterrows():
            name = str(row[name_col]) if name_col in self.df.columns else "Unknown"
            phone = str(row[phone_col]) if phone_col in self.df.columns else "N/A"
            self.tree.insert("", "end", values=(idx + 1, name, phone, "Pending", "-", ""))

    # WhatsApp status and Node process management
    def start_node_service(self):
        # Avoid double-spawning
        if self.node_process and self.node_process.poll() is None:
            return

        self.service_lbl.configure(text="Local Node Service: Launching...", text_color=("#f59e0b", "#f59e0b"))
        
        # Prepare environment containing git and node paths if they are not in environment variables
        env = os.environ.copy()
        
        # Inject known install paths for Git, Node.js into PATH
        extra_paths = [
            r"C:\Program Files\Git\cmd",
            r"C:\Program Files\Git\bin",
            r"C:\Program Files (x86)\Git\cmd",
            r"C:\Program Files\nodejs",
            r"C:\Program Files (x86)\nodejs",
            r"C:\Users\PRANAYA\AppData\Roaming\npm",
        ]
        for ep in extra_paths:
            if os.path.exists(ep) and ep not in env.get("PATH", ""):
                env["PATH"] = ep + os.pathsep + env.get("PATH", "")

        # Determine if we are running as a packaged executable
        if getattr(sys, 'frozen', False):
            base_dir = sys._MEIPASS
            node_exe = os.path.join(base_dir, "node.exe")
            service_dir = os.path.join(base_dir, "whatsapp_service")
            
            # Persistent session and logs directory alongside the EXE
            exe_dir = os.path.dirname(sys.executable)
            env["WA_AUTH_PATH"] = os.path.join(exe_dir, "whatsapp_session")
            log_path = os.path.join(exe_dir, "node_service.log")
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            node_exe = r"C:\Program Files\nodejs\node.exe"
            if not os.path.exists(node_exe):
                node_exe = "node"
            service_dir = os.path.join(base_dir, "..", "whatsapp_service")
            
            # Default local auth_info folder inside service_dir for development
            env["WA_AUTH_PATH"] = os.path.join(service_dir, "auth_info")
            log_path = os.path.join(service_dir, "node_service.log")
        
        # Start Node server
        try:
            # Hide command prompt window on Windows
            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            self.node_log_file = open(log_path, "w", encoding="utf-8")

            self.node_process = subprocess.Popen(
                [node_exe, "server.js"],
                cwd=service_dir,
                env=env,
                stdout=self.node_log_file,
                stderr=self.node_log_file,
                creationflags=creation_flags
            )
            
            self.service_lbl.configure(text="Local Node Service: Active", text_color=("#10b981", "#10b981"))
            print("Successfully launched background Node service process.")
        except Exception as e:
            self.service_lbl.configure(text="Local Node Service: Error launching", text_color=("#f43f5e", "#f43f5e"))
            print(f"Error starting Node service: {str(e)}")
            messagebox.showerror(
                "Service Launcher Error",
                f"Failed to launch WhatsApp background microservice.\nMake sure Node.js is installed.\n\nError: {str(e)}"
            )
            return



    def logout_whatsapp(self):
        if self.server_status == "disconnected":
            messagebox.showwarning("Warning", "WhatsApp server is not reachable.")
            return

        if messagebox.askyesno("Reset Session", "Are you sure you want to log out and reset the WhatsApp session? This will force a new QR code scan."):
            try:
                r = requests.post(f"{self.server_api_url}/logout", timeout=5)
                if r.status_code == 200:
                    messagebox.showinfo("Success", "WhatsApp session reset. Generating new QR code...")
                    self.reset_qr_display("Generating QR code...")
                else:
                    messagebox.showerror("Error", f"Failed to reset session: {r.text}")
            except Exception as e:
                messagebox.showerror("Error", f"Request failed: {str(e)}")

    def safe_configure_qr_label(self, image=None, text=""):
        try:
            self.qr_label.configure(image=image, text=text)
            self.qr_label.image = image
        except Exception:
            # Recreate label to clear any corrupted image state
            try:
                self.qr_label.destroy()
            except Exception:
                pass
            self.qr_label = ctk.CTkLabel(
                self.qr_container, 
                text=text, 
                text_color=("#64748b", "#94a3b8"),
                wraplength=200,
                font=ctk.CTkFont(size=13)
            )
            self.qr_label.grid(row=0, column=0, sticky="nsew", padx=25, pady=25)
            self.qr_label.image = image
            if image:
                try:
                    self.qr_label.configure(image=image, text="")
                except Exception:
                    pass

    def reset_qr_display(self, message="Waiting for QR Code..."):
        self.last_qr_b64 = None
        self.safe_configure_qr_label(image=None, text=message)

    def change_appearance_mode(self, new_mode):
        ctk.set_appearance_mode(new_mode)

    def monitor_server_status(self):
        # Background network request to prevent GUI lagging
        def fetch_status():
            try:
                r = requests.get(f"{self.server_api_url}/status", timeout=2)
                if r.status_code == 200:
                    data = r.json()
                    self.after(0, lambda: self.update_connection_status(data))
                else:
                    self.after(0, self.set_server_offline)
            except Exception:
                self.after(0, self.set_server_offline)

        t = threading.Thread(target=fetch_status, daemon=True)
        t.start()
        
        # Schedule check again in 2 seconds
        self.after(2000, self.monitor_server_status)

    def set_server_offline(self):
        self.server_status = "disconnected"
        self.status_dot.configure(text_color=("#f43f5e", "#f43f5e"))
        self.status_lbl.configure(text="Offline (Node service stopped)")
        self.reset_qr_display("Start the Local Node Service to sync WhatsApp connection.")

    def update_connection_status(self, data):
        status = data.get("status", "disconnected")
        qr_b64 = data.get("qr")
        
        self.server_status = status

        if status == "connected":
            self.status_dot.configure(text_color=("#10b981", "#10b981")) # Green
            self.status_lbl.configure(text="Connected")
            
            # Render success graphic or text
            self.safe_configure_qr_label(image=None, text="✓ Synced\nReady to send messages!")
            
        elif status == "qr":
            self.status_dot.configure(text_color=("#f59e0b", "#f59e0b")) # Orange/Yellow
            self.status_lbl.configure(text="Waiting for QR Code Scan")
            
            if qr_b64:
                if qr_b64 != getattr(self, "last_qr_b64", None):
                    self.last_qr_b64 = qr_b64
                    try:
                        # Parse base64 image
                        header, encoded = qr_b64.split(",", 1)
                        image_bytes = base64.b64decode(encoded)
                        pil_img = Image.open(io.BytesIO(image_bytes))
                        
                        # Resize and display
                        self.qr_image = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(200, 200))
                        self.safe_configure_qr_label(image=self.qr_image, text="")
                    except Exception as e:
                        self.reset_qr_display(f"Error rendering QR:\n{str(e)}")
            else:
                self.reset_qr_display("Fetching QR Code...")
                
        elif status == "connecting":
            self.status_dot.configure(text_color=("#f59e0b", "#f59e0b"))
            self.status_lbl.configure(text="Connecting to WhatsApp...")
            self.reset_qr_display("Establishing connection...")
            
        else: # disconnected
            self.status_dot.configure(text_color=("#f43f5e", "#f43f5e"))
            self.status_lbl.configure(text="Disconnected")
            self.reset_qr_display("Authentication required.\nGenerate QR code or verify internet.")

    # Campaign Configurations Validations
    def validate_campaign_setup(self, show_success=True):
        if self.server_status != "connected":
            messagebox.showwarning("Validation Warning", "WhatsApp is not connected. Please connect your phone before starting the campaign.")
            return False

        if self.df is None:
            messagebox.showwarning("Validation Warning", "No contacts Excel sheet has been loaded. Please browse and load a valid contacts list.")
            return False

        phone_col = self.combo_phone_col.get()
        name_col = self.combo_name_col.get()
        
        if phone_col == "- Select Column -" or name_col == "- Select Column -":
            messagebox.showwarning("Validation Warning", "Please specify the Phone and Name columns mapping first.")
            return False

        msg_body = self.txt_message.get("0.0", "end-1c").strip()
        if not msg_body:
            messagebox.showwarning("Validation Warning", "The message template body cannot be empty.")
            return False

        # Image attachment check
        if self.check_image.get():
            img_path = self.entry_image_path.get().strip()
            if not img_path:
                messagebox.showwarning("Validation Warning", "Please specify an image file path or uncheck 'Attach PNG Image'.")
                return False
            if not os.path.exists(img_path):
                messagebox.showwarning("Validation Warning", f"Image file not found at:\n{img_path}")
                return False

        # PDF attachment check
        if self.check_pdf.get():
            pdf_path = self.entry_pdf_path.get().strip()
            if not pdf_path:
                messagebox.showwarning("Validation Warning", "Please specify a PDF document path or uncheck 'Attach PDF Document'.")
                return False
            if not os.path.exists(pdf_path):
                messagebox.showwarning("Validation Warning", f"PDF file not found at:\n{pdf_path}")
                return False

        if show_success:
            messagebox.showinfo("Campaign Config Validated", "All configurations are valid. Ready to start sending!")
        return True

    # Campaign Send Action Handlers
    def start_campaign(self):
        if self.campaign_running:
            # If paused, resume
            if self.campaign_paused:
                self.campaign_paused = False
                self.btn_pause_campaign.configure(text="⏸ Pause")
                self.lbl_progress_text.configure(text="Resuming campaign...")
                return
            return

        if not self.validate_campaign_setup(show_success=False):
            return

        # Prepare parameters
        self.campaign_running = True
        self.campaign_paused = False
        
        # Reset counters
        self.sent_count = 0
        self.failed_count = 0
        self.current_index = 0
        self.campaign_logs = []

        self.lbl_sent_val.configure(text="0")
        self.lbl_failed_val.configure(text="0")
        self.lbl_progress_val.configure(text="0%")
        self.progress_bar.set(0)
        self.reset_treeview()

        # Update button states
        self.btn_start_campaign.configure(state="disabled")
        self.btn_pause_campaign.configure(state="normal", text="⏸ Pause")
        self.btn_stop_campaign.configure(state="normal")
        self.btn_export_logs.configure(state="disabled")
        
        # Disable tabs config changes
        self.entry_excel_path.configure(state="disabled")
        self.btn_browse_excel.configure(state="disabled")
        self.combo_phone_col.configure(state="disabled")
        self.combo_name_col.configure(state="disabled")
        self.txt_message.configure(state="disabled")
        self.check_image.configure(state="disabled")
        self.btn_browse_image.configure(state="disabled")
        self.check_pdf.configure(state="disabled")
        self.btn_browse_pdf.configure(state="disabled")
        self.slider_min_delay.configure(state="disabled")
        self.slider_max_delay.configure(state="disabled")
        self.slider_batch_size.configure(state="disabled")
        self.slider_batch_cooldown.configure(state="disabled")
        self.chk_antiban.configure(state="disabled")
        
        # Switch to dashboard tab
        self.tabview.set("2. Dashboard & Progress")

        # Run campaign in background thread
        self.start_time = time.time()
        self.campaign_thread = threading.Thread(target=self.run_send_loop, daemon=True)
        self.campaign_thread.start()
        
        # Run timer thread
        self.update_campaign_timer()

    def pause_campaign(self):
        if not self.campaign_running:
            return
            
        if self.campaign_paused:
            self.campaign_paused = False
            self.btn_pause_campaign.configure(text="⏸ Pause")
            self.lbl_progress_text.configure(text="Resuming sending messages...")
        else:
            self.campaign_paused = True
            self.btn_pause_campaign.configure(text="▶ Resume")
            self.lbl_progress_text.configure(text="Campaign paused. Waiting for manual resume.")

    def stop_campaign(self):
        if not self.campaign_running:
            return
            
        if messagebox.askyesno("Stop Campaign", "Are you sure you want to stop the bulk sending campaign? Progress will be saved, but sending will terminate."):
            self.campaign_running = False
            self.campaign_paused = False
            self.lbl_progress_text.configure(text="Terminating campaign...")

    def update_campaign_timer(self):
        if not self.campaign_running:
            return
            
        elapsed = int(time.time() - self.start_time)
        hrs = elapsed // 3600
        mins = (elapsed % 3600) // 60
        secs = elapsed % 60
        self.lbl_time_elapsed.configure(text=f"Time Elapsed: {hrs:02d}:{mins:02d}:{secs:02d}")
        
        self.after(1000, self.update_campaign_timer)

    # Threaded Send Loop Execution
    def run_send_loop(self):
        import random
        
        phone_col = self.combo_phone_col.get()
        name_col = self.combo_name_col.get()
        msg_template = self.txt_message.get("0.0", "end-1c")
        
        # Read attachments if toggled
        image_path = self.entry_image_path.get().strip() if self.check_image.get() else None
        pdf_path = self.entry_pdf_path.get().strip() if self.check_pdf.get() else None

        min_delay = int(self.slider_min_delay.get())
        max_delay = int(self.slider_max_delay.get())
        batch_size = int(self.slider_batch_size.get())
        batch_cooldown = int(self.slider_batch_cooldown.get())

        total_rows = len(self.df)
        current_batch_count = 0

        for idx, row in self.df.iterrows():
            self.current_index = idx

            # 1. Check if user clicked STOP
            if not self.campaign_running:
                break

            # 2. Check if user clicked PAUSE
            while self.campaign_paused:
                if not self.campaign_running:
                    break
                time.sleep(0.5)
            
            if not self.campaign_running:
                break

            # Populate display properties
            name = str(row[name_col]) if name_col in self.df.columns else "Unknown"
            phone = str(row[phone_col]).strip()
            
            # Format number: remove symbols, format string
            cleaned_phone = re.sub(r"\D", "", phone)
            
            # Auto-prepend India country code if it is a 10-digit mobile number
            if len(cleaned_phone) == 10 and cleaned_phone[0] in ("6", "7", "8", "9"):
                cleaned_phone = "91" + cleaned_phone
            
            # Notify UI: currently sending
            self.update_log_status_in_ui(idx, "Sending...")
            self.lbl_progress_text.configure(text=f"Sending message {idx+1} of {total_rows} to {name}...")

            # Format template message
            custom_msg = msg_template
            for col in self.df.columns:
                custom_msg = custom_msg.replace(f"{{{col}}}", str(row[col]))

            # Apply Anti-Ban protections (Spintax + Hidden & visible hashes)
            if self.chk_antiban.get():
                custom_msg = self.parse_spintax(custom_msg)
                ref_id = f"{random.randint(1000, 9999)}"
                zws = "\u200B" * random.randint(1, 5)
                custom_msg += f"\n\n{zws}[Ref: {ref_id}]"

            # Send API request
            success = False
            error_msg = ""
            sent_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            try:
                payload = {
                    "phone": cleaned_phone,
                    "message": custom_msg
                }
                if image_path:
                    payload["imagePath"] = image_path
                if pdf_path:
                    payload["pdfPath"] = pdf_path

                r = requests.post(f"{self.server_api_url}/send", json=payload, timeout=25)
                
                if r.status_code == 200:
                    success = True
                    self.sent_count += 1
                else:
                    error_data = r.json()
                    error_msg = error_data.get("error", f"HTTP {r.status_code} Error")
                    self.failed_count += 1
            except Exception as e:
                error_msg = f"Network Error: {str(e)}"
                self.failed_count += 1

            # Update database logs
            self.campaign_logs.append({
                "Row": idx + 1,
                "Name": name,
                "Phone": phone,
                "Status": "Sent" if success else "Failed",
                "Sent Time": sent_time,
                "Error Details": error_msg
            })

            # Update UI for specific row
            status_text = "Sent" if success else "Failed"
            self.update_log_status_in_ui(idx, status_text, sent_time, error_msg)
            
            # Update general stats
            self.update_statistics_ui(total_rows)

            # 3. Check delay and batching (if not the last contact)
            if idx < total_rows - 1:
                current_batch_count += 1
                
                # Check if batch cooldown is triggered
                if current_batch_count >= batch_size:
                    current_batch_count = 0
                    cooldown_msg = f"Batch completed. Cooling down for {batch_cooldown}s..."
                    print(cooldown_msg)
                    
                    # Sleep in small chunks to detect cancel/pause instantly
                    for s in range(batch_cooldown):
                        if not self.campaign_running:
                            break
                        while self.campaign_paused:
                            if not self.campaign_running:
                                break
                            time.sleep(0.5)
                        self.lbl_progress_text.configure(text=f"Batch Cooldown: {batch_cooldown - s}s remaining...")
                        time.sleep(1)
                else:
                    # Standard message delay
                    delay = random.randint(min_delay, max_delay)
                    for d in range(delay):
                        if not self.campaign_running:
                            break
                        while self.campaign_paused:
                            if not self.campaign_running:
                                break
                            time.sleep(0.5)
                        self.lbl_progress_text.configure(text=f"Delay: next message in {delay - d}s...")
                        time.sleep(1)

        # Wrap up campaign execution
        self.campaign_running = False
        self.campaign_paused = False
        self.finalize_campaign_ui()

    # Thread-Safe UI Update Handlers
    def update_log_status_in_ui(self, index, status, sent_time="-", error_msg=""):
        # Find item in treeview by index (row index maps directly to tree children indices)
        children = self.tree.get_children()
        if index < len(children):
            item_id = children[index]
            current_vals = list(self.tree.item(item_id, "values"))
            current_vals[3] = status # Status column
            current_vals[4] = sent_time # Time column
            current_vals[5] = error_msg # Error Details
            
            # Update item in main GUI thread
            self.tree.item(item_id, values=current_vals)

    def update_statistics_ui(self, total):
        processed = self.sent_count + self.failed_count
        progress_pct = int((processed / total) * 100) if total > 0 else 0
        
        self.lbl_sent_val.configure(text=str(self.sent_count))
        self.lbl_failed_val.configure(text=str(self.failed_count))
        self.lbl_progress_val.configure(text=f"{progress_pct}%")
        self.progress_bar.set(processed / total)

    def finalize_campaign_ui(self):
        # Restore button states
        self.btn_start_campaign.configure(state="normal")
        self.btn_pause_campaign.configure(state="disabled")
        self.btn_stop_campaign.configure(state="disabled")
        
        if len(self.campaign_logs) > 0:
            self.btn_export_logs.configure(state="normal")

        # Enable configuration fields
        self.entry_excel_path.configure(state="normal")
        self.btn_browse_excel.configure(state="normal")
        self.combo_phone_col.configure(state="normal")
        self.combo_name_col.configure(state="normal")
        self.txt_message.configure(state="normal")
        self.check_image.configure(state="normal")
        self.toggle_media_fields() # Recovers fields enabled state
        self.check_pdf.configure(state="normal")
        self.slider_min_delay.configure(state="normal")
        self.slider_max_delay.configure(state="normal")
        self.slider_batch_size.configure(state="normal")
        self.slider_batch_cooldown.configure(state="normal")
        self.chk_antiban.configure(state="normal")

        total_processed = self.sent_count + self.failed_count
        self.lbl_progress_text.configure(
            text=f"Campaign finished! Sent: {self.sent_count}, Failed: {self.failed_count} (Total: {total_processed}).",
            text_color=("#10b981", "#10b981") if self.failed_count == 0 else "#f59e0b"
        )
        
        # Open success dialog box
        messagebox.showinfo("Campaign Completed", f"Bulk sending completed!\n\nSuccessful: {self.sent_count}\nFailed: {self.failed_count}")

    def export_logs(self):
        if not self.campaign_logs:
            return
            
        file_path = filedialog.asksaveasfilename(
            title="Save Delivery Report",
            defaultextension=".xlsx",
            filetypes=[("Excel Files", "*.xlsx")],
            initialfile=f"WhatsApp_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        )
        if file_path:
            try:
                report_df = pd.DataFrame(self.campaign_logs)
                report_df.to_excel(file_path, index=False)
                messagebox.showinfo("Export Success", f"Delivery report exported successfully to:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Export Failed", f"Failed to export report Excel file:\n{str(e)}")

    def on_closing(self):
        if self.node_process:
            print("Terminating local background Node service...")
            try:
                self.node_process.terminate()
                self.node_process.wait(timeout=2)
            except Exception as e:
                print(f"Error terminating Node process: {str(e)}")
        if hasattr(self, 'node_log_file') and self.node_log_file:
            try:
                self.node_log_file.close()
            except Exception:
                pass
        self.destroy()

if __name__ == "__main__":
    app = WhatsAppSenderApp()
    app.mainloop()
