"""Shared English / Thai translation catalog for router-owned UI chrome."""
from __future__ import annotations

import json

SUPPORTED_LANGS = ("en", "th")
DEFAULT_LANG = "en"

# Unified UI language key shared across Dashboard, Mission Control Strip,
# Files, Studio, and terminal chrome. Kept synchronized with the legacy
# keyboard language key so existing Thai keyboard users upgrade seamlessly.
UI_LANG_STORAGE_KEY = "holygravity.lang"
KEYBOARD_LANG_STORAGE_KEY = "holygravity.keyboard.lang"

UI_STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "page.dashboardTitle": "HolyGravity — Dashboard",
        "nav.ariaLabel": "HolyGravity navigation",
        "nav.home": "Home",
        "nav.agent": "Agent",
        "nav.studio": "Studio",
        "nav.files": "Files",
        "nav.shell": "Shell",
        "nav.database": "Database",
        "nav.databaseTitle": "Open pgAdmin in a new tab",
        "nav.langSwitchToTh": "Switch interface and keyboard to Thai",
        "nav.langSwitchToEn": "Switch interface and keyboard to English",
        "nav.keyboardShow": "Show on-screen keyboard",
        "nav.keyboardHide": "Hide on-screen keyboard",
        "nav.upload": "Upload",
        "nav.uploadTitle": "Attach image or file",
        "hero.title": "Ready to vibe code?",
        "hero.subtitle": (
            "Describe your app to agy, preview it live, and undo mistakes in one click."
        ),
        "hero.startCoding": "Start Coding (/agy)",
        "hero.openStudio": "Open Split Studio (/studio)",
        "hero.openFiles": "Browse Files",
        "hero.openShell": "Open Shell",
        "hero.openDatabase": "Database UI",
        "checklist.title": "First-Run Status Checklist",
        "checklist.summaryDefault": "Getting started",
        "checklist.hide": "Hide",
        "checklist.show": "Show",
        "checklist.agyTitle": "Antigravity (agy) — Sign in to start coding",
        "checklist.agyHint": (
            "Open /agy, choose Google OAuth, open the sign-in link, and paste the code."
        ),
        "checklist.agyAction": "Open /agy",
        "checklist.gitTitle": "Git Identity & Shell — Optional personal commit author",
        "checklist.gitHint": (
            "Open /shell anytime to run commands or set your own Git name and email."
        ),
        "checklist.gitAction": "Open /shell",
        "checklist.dbTitle": "PostgreSQL & pgAdmin — Built-in database ready",
        "checklist.dbHint": (
            "Inspect tables and run SQL queries in pgAdmin without exposing extra ports."
        ),
        "checklist.dbAction": "Open /database",
        "apps.title": "Running Apps",
        "apps.badgeReady": "Preview ready",
        "apps.emptyTitle": "No running web apps detected yet",
        "apps.emptyBody": (
            "Ask agy to start a dev server or Docker app. Active web ports will appear "
            "here with one-click Preview and Studio links."
        ),
        "apps.emptyAction": "Open Studio",
        "apps.preview": "Preview",
        "apps.open": "Open",
        "projects.title": "Workspace Projects & Time Machine",
        "projects.badgeReady": "/workspace",
        "projects.emptyTitle": "Your projects and checkpoints live here",
        "projects.emptyBody": (
            "Create a project in /workspace using agy or the shell, or upload files "
            "through the Files browser to start building."
        ),
        "projects.browseFiles": "Open Files",
        "projects.save": "Save",
        "projects.undo": "Undo",
        "projects.env": ".env",
        "projects.zip": "ZIP",
    },
    "th": {
        "page.dashboardTitle": "HolyGravity — แดชบอร์ด",
        "nav.ariaLabel": "แถบนำทาง HolyGravity",
        "nav.home": "หน้าหลัก",
        "nav.agent": "เอเจนต์",
        "nav.studio": "สตูดิโอ",
        "nav.files": "ไฟล์",
        "nav.shell": "เทอร์มินัล",
        "nav.database": "ฐานข้อมูล",
        "nav.databaseTitle": "เปิด pgAdmin ในแท็บใหม่",
        "nav.langSwitchToTh": "สลับภาษาและคีย์บอร์ดเป็นภาษาไทย",
        "nav.langSwitchToEn": "สลับภาษาและคีย์บอร์ดเป็นภาษาอังกฤษ",
        "nav.keyboardShow": "แสดงคีย์บอร์ดบนหน้าจอ",
        "nav.keyboardHide": "ซ่อนคีย์บอร์ดบนหน้าจอ",
        "nav.upload": "แนบไฟล์",
        "nav.uploadTitle": "แนบรูปภาพหรือไฟล์",
        "hero.title": "พร้อมเริ่ม Vibe Code แล้วหรือยัง?",
        "hero.subtitle": (
            "พิมพ์บอก agy ให้สร้างแอป ดูตัวอย่างสด และกดย้อนกลับได้ในคลิกเดียว"
        ),
        "hero.startCoding": "เริ่มคุยกับ AI (/agy)",
        "hero.openStudio": "เปิดหน้าจอคู่ (/studio)",
        "hero.openFiles": "จัดการไฟล์",
        "hero.openShell": "เปิดเทอร์มินัล",
        "hero.openDatabase": "จัดการฐานข้อมูล",
        "checklist.title": "เช็กลิสต์เริ่มต้นใช้งาน",
        "checklist.summaryDefault": "ขั้นตอนเริ่มต้น",
        "checklist.hide": "ซ่อน",
        "checklist.show": "แสดง",
        "checklist.agyTitle": "Antigravity (agy) — ล็อกอินเพื่อเริ่มเขียนโค้ด",
        "checklist.agyHint": (
            "เปิด /agy เลือก Google OAuth เปิดลิงก์ล็อกอิน แล้วนำโค้ดกลับมาวาง"
        ),
        "checklist.agyAction": "เปิด /agy",
        "checklist.gitTitle": "ชื่อผู้ใช้ Git และเทอร์มินัล — ตั้งชื่อผู้บันทึกโค้ดได้ตามต้องการ",
        "checklist.gitHint": (
            "เปิด /shell ได้ทุกเมื่อเพื่อรันคำสั่งหรือตั้งชื่อและอีเมล Git ของคุณ"
        ),
        "checklist.gitAction": "เปิด /shell",
        "checklist.dbTitle": "PostgreSQL และ pgAdmin — ฐานข้อมูลพร้อมใช้งานในตัว",
        "checklist.dbHint": (
            "ดูตารางและรันคำสั่ง SQL ใน pgAdmin ได้ทันทีโดยไม่ต้องเปิดพอร์ตเพิ่ม"
        ),
        "checklist.dbAction": "เปิด /database",
        "apps.title": "แอปที่กำลังรันอยู่",
        "apps.badgeReady": "พร้อมดูตัวอย่าง",
        "apps.emptyTitle": "ยังไม่พบเว็บแอปที่กำลังรันอยู่",
        "apps.emptyBody": (
            "สั่งให้ agy รัน dev server หรือแอป Docker แล้วลิงก์ดูตัวอย่างสดและสตูดิโอจะแสดงที่นี่"
        ),
        "apps.emptyAction": "เปิดสตูดิโอ",
        "apps.preview": "ดูตัวอย่าง",
        "apps.open": "เปิดตรง",
        "projects.title": "โปรเจกต์ & ย้อนเวลา (Time Machine)",
        "projects.badgeReady": "/workspace",
        "projects.emptyTitle": "โปรเจกต์และจุดเซฟของคุณจะแสดงที่นี่",
        "projects.emptyBody": (
            "เริ่มสร้างโปรเจกต์ใน /workspace ด้วย agy หรือเทอร์มินัล หรืออัปโหลดไฟล์ผ่านหน้าจัดการไฟล์"
        ),
        "projects.browseFiles": "เปิดหน้าไฟล์",
        "projects.save": "บันทึกจุดเซฟ",
        "projects.undo": "ย้อนกลับ",
        "projects.env": "แก้ .env",
        "projects.zip": "โหลด ZIP",
    },
}


def translate(key: str, lang: str = DEFAULT_LANG) -> str:
    """Return the localized string for *key*, falling back to English."""
    catalog = UI_STRINGS.get(lang, UI_STRINGS[DEFAULT_LANG])
    if key in catalog:
        return catalog[key]
    return UI_STRINGS[DEFAULT_LANG].get(key, key)


def ui_strings_json() -> str:
    """Serialize ``UI_STRINGS`` safely for inline ``<script>`` embedding."""
    raw = json.dumps(UI_STRINGS, ensure_ascii=False, separators=(",", ":"))
    # Escape closing script tags / HTML comment starts so inline JS stays safe.
    return raw.replace("</", "<\\/").replace("<!--", "<\\!--")
