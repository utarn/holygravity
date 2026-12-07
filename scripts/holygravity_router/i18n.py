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
        "page.filesTitle": "HolyGravity — Files",
        "page.studioTitle": "HolyGravity — Studio",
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
        "upload.dropTitle": "Drop files to upload",
        "upload.dropHintAgy": (
            "Images & videos attach inline; other files insert as @path"
        ),
        "upload.dropHintShell": (
            "Files save to /workspace/.uploads/ and paste into shell"
        ),
        "upload.uploading": "Uploading...",
        "upload.uploadedMedia": "Attached to agy",
        "upload.uploadedFile": "Inserted path",
        "upload.uploadedShell": "Saved to /workspace/.uploads/",
        "upload.copyPath": "Copy path",
        "upload.copied": "Copied!",
        "upload.reinsert": "Re-insert",
        "upload.reinserted": "Inserted!",
        "upload.dismiss": "Dismiss",
        "upload.errorGeneric": "Upload failed",
        "upload.errorTooLarge": (
            "File too large (max 25 MiB per file, 50 MiB total)"
        ),
        "upload.errorAuth": "Authentication required — refresh and sign in again",
        "upload.errorCsrf": (
            "Upload blocked by security check — refresh the page and retry"
        ),
        "upload.errorNetwork": "Network error while uploading",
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
        "checklist.summaryReady": "All required checks ready",
        "checklist.summaryNeedsSetup": "Setup needed",
        "checklist.summaryChecking": "Checking services...",
        "checklist.summaryError": "Status check unavailable",
        "checklist.hide": "Hide",
        "checklist.show": "Show",
        "checklist.recheck": "Recheck",
        "checklist.rechecking": "Checking...",
        "checklist.copy": "Copy",
        "checklist.copied": "Copied!",
        "checklist.requiredTag": "Required",
        "checklist.optionalTag": "Optional",
        "checklist.loadError": (
            "Could not load /api/status. Click Recheck to try again."
        ),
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
        "checklist.item.agy.name": "Antigravity (agy)",
        "checklist.item.agy.okOauth": "Signed in via Google OAuth.",
        "checklist.item.agy.okApiKey": "Authenticated via Gemini API key.",
        "checklist.item.agy.okAdc": (
            "Authenticated via Application Default Credentials (ADC)."
        ),
        "checklist.item.agy.missing": (
            "Not signed in yet. Open /agy, choose Google OAuth, open the sign-in link "
            "in your browser, and paste the authorization code back into the terminal."
        ),
        "checklist.item.agy.corruptedRace": (
            'OAuth token was corrupted ({"token": null} race). Do not start a second '
            "agy process. Remove the broken token in /shell, then reopen /agy to sign in again."
        ),
        "checklist.item.agy.corrupted": (
            "OAuth token file is unreadable or invalid. Remove the broken file in /shell, "
            "then reopen /agy to sign in again."
        ),
        "checklist.item.agy.expired": (
            "Short-lived access token expired with no refresh token. Open /agy to sign in again."
        ),
        "checklist.item.agy.missingGeminiKey": (
            'settings.json sets modelProvider: "gemini", but GEMINI_API_KEY is unset. '
            "Add GEMINI_API_KEY to your environment or switch settings.json back to OAuth."
        ),
        "checklist.item.agy.ignoredGeminiKey": (
            "GEMINI_API_KEY is set, but ~/.gemini/antigravity-cli/settings.json does not set "
            '"modelProvider": "gemini". Add that setting for API key mode, or sign in via Google OAuth in /agy.'
        ),
        "checklist.item.agy.adcMissing": (
            "AGY_ADC_AUTH=true is enabled, but ADC credentials are missing or invalid. "
            "Provide a valid JSON file at GOOGLE_APPLICATION_CREDENTIALS or ~/.config/gcloud/application_default_credentials.json."
        ),
        "checklist.item.agy.permWarn": (
            "Advisory: token permissions are too open — run chmod 600 ~/.gemini/antigravity-cli/antigravity-oauth-token."
        ),
        "checklist.item.agy.mismatchWarn": (
            'Advisory: GEMINI_API_KEY is ignored unless settings.json sets "modelProvider": "gemini".'
        ),
        "checklist.item.postgres.name": "Companion PostgreSQL",
        "checklist.item.postgres.ok": (
            "Accepting connections and ready for your apps and pgAdmin."
        ),
        "checklist.item.postgres.unconfigured": (
            "Not configured (PGHOST and DATABASE_URL are unset). Start the Core stack with PostgreSQL if your app needs a database."
        ),
        "checklist.item.postgres.starting": (
            "PostgreSQL is still starting up. Wait a few seconds and click Recheck."
        ),
        "checklist.item.postgres.unreachable": (
            "Cannot reach PostgreSQL. Confirm the companion postgres service is running in Docker Compose."
        ),
        "checklist.item.postgres.timeout": (
            "PostgreSQL health check timed out. Check container health or click Recheck."
        ),
        "checklist.item.postgres.misconfigured": (
            "PostgreSQL connection settings (PGHOST, PGPORT, or DATABASE_URL) look invalid."
        ),
        "checklist.item.gh.name": "GitHub CLI (gh)",
        "checklist.item.gh.okEnv": "Authenticated via environment token.",
        "checklist.item.gh.okHosts": "Authenticated offline via hosts.yml.",
        "checklist.item.gh.keyring": (
            "Account found in hosts.yml, but its token is in a host desktop keyring that "
            "cannot be read inside this container. Run gh auth login in /shell."
        ),
        "checklist.item.gh.missing": (
            "Optional: sign in to push repositories or create pull requests from /shell."
        ),
        "checklist.item.gh.corrupted": (
            "gh hosts.yml is unreadable or invalid YAML. Run gh auth login in /shell to recreate it."
        ),
        "checklist.item.git.name": "Git Identity",
        "checklist.item.git.ok": "Persisted commit author identity configured.",
        "checklist.item.git.ephemeral": (
            "Identity works right now, but is stored outside ~/.config/git/config and will "
            "reset on container recreate. Save it to the persisted config in /shell."
        ),
        "checklist.item.git.placeholder": (
            "Using the default placeholder identity (HolyGravity User). Set your real name "
            "and email in the persisted Git config so commits survive container rebuilds."
        ),
        "checklist.item.git.missing": (
            "Git user.name or user.email is not set yet. Set both in the persisted Git config before committing."
        ),
        "checklist.item.git.error": (
            "Could not read Git configuration. Inspect your config in /shell."
        ),
        "checklist.item.docker.name": "Docker Socket",
        "checklist.item.docker.ok": "Docker daemon socket is reachable.",
        "checklist.item.docker.unmounted": (
            "Docker socket is not mounted (optional). In-container dev servers and previews still work normally."
        ),
        "checklist.item.docker.permDenied": (
            "Docker socket is mounted, but permission was denied. Check socket group access or container startup logs."
        ),
        "checklist.item.docker.external": (
            "External DOCKER_HOST is configured (not probed locally)."
        ),
        "checklist.item.docker.unreachable": (
            "Docker socket is present, but the daemon did not respond to /_ping."
        ),
        "checklist.item.genericError": (
            "This check returned an unexpected error. Click Recheck to retry."
        ),
        "apps.title": "Running Apps",
        "apps.badgeReady": "Preview ready",
        "apps.countOne": "1 running",
        "apps.countMany": "{n} running",
        "apps.refresh": "Refresh",
        "apps.refreshing": "Refreshing...",
        "apps.emptyTitle": "No running web apps detected yet",
        "apps.emptyBody": (
            "Ask agy to start a dev server or Docker app. Active web ports will appear "
            "here with one-click Preview and Studio links."
        ),
        "apps.startAgy": "Start Coding (/agy)",
        "apps.emptyAction": "Open Studio",
        "apps.studio": "Studio",
        "apps.preview": "Preview",
        "apps.open": "Open",
        "apps.openDirectTitle": "Open directly on local host in a new tab",
        "apps.sourceContainer": "In-container",
        "apps.sourceDocker": "Docker sibling",
        "apps.loadError": "Could not load running apps from /api/apps.",
        "apps.retry": "Retry",
        "projects.title": "Workspace Projects & Time Machine",
        "projects.badgeReady": "/workspace",
        "projects.emptyTitle": "Your projects and checkpoints live here",
        "projects.emptyBody": (
            "Create a project in /workspace using agy or the shell, or upload files "
            "through the Files browser to start building."
        ),
        "projects.browseFiles": "Open Files",
        "projects.openFiles": "Files",
        "projects.save": "Save",
        "projects.saveCheckpoint": "Save Checkpoint",
        "projects.saving": "Saving...",
        "projects.undo": "Undo",
        "projects.undoing": "Undoing...",
        "projects.redo": "Redo",
        "projects.redoing": "Redoing...",
        "projects.notePlaceholder": "Optional note (e.g. Working login)",
        "projects.timelineShow": "Timeline",
        "projects.timelineHide": "Hide timeline",
        "projects.timelineLoading": "Loading checkpoints...",
        "projects.timelineEmpty": "No saved checkpoints yet.",
        "projects.timelineError": "Could not load checkpoint timeline.",
        "projects.restorePoint": "Restore this point",
        "projects.restoring": "Restoring...",
        "projects.currentPoint": "Current",
        "projects.statusUntracked": "Not tracked yet",
        "projects.statusAllSaved": "All saved",
        "projects.statusUnsaved": "Unsaved changes",
        "projects.checkpointOne": "1 checkpoint",
        "projects.checkpointMany": "{n} checkpoints",
        "projects.latestLabel": "Latest:",
        "projects.env": ".env",
        "projects.envTitle": "Open .env in masked editor",
        "projects.envExampleTitle": "Create .env from .env.example",
        "projects.zip": "ZIP",
        "projects.downloadZip": "Download ZIP",
        "projects.downloadZipTitle": (
            "Download clean project ZIP (excludes node_modules, .git, caches, .uploads, and .env by default)"
        ),
        "projects.includeEnv": "Include .env",
        "projects.includeEnvTitle": (
            "Opt in to include .env secret files in the ZIP archive"
        ),
        "projects.refresh": "Refresh",
        "projects.loadError": "Could not load projects from /workspace.",
        "projects.retry": "Retry",
        "projects.feedbackSaved": "Checkpoint saved.",
        "projects.feedbackNoChanges": "Already up to date — no new changes to save.",
        "projects.feedbackUndone": "Restored previous state. Click Redo if you want it back.",
        "projects.feedbackAlreadyTarget": "Already at that checkpoint.",
        "projects.feedbackRedone": "Restored your pre-undo work.",
        "projects.feedbackError": "Action failed. Please try again.",
        "projects.feedbackSecretsProtected": "Secret files were automatically protected from Git.",
        "files.title": "Workspace Files",
        "files.subtitle": "Browse /workspace, upload files, and edit configs or .env secrets safely.",
        "files.uploadsShortcut": ".uploads",
        "files.uploadsShortcutTitle": "Open /workspace/.uploads",
        "files.upload": "Upload",
        "files.uploadTitle": "Upload files to this folder (max 25 MiB/file, 50 MiB/request)",
        "files.newFolder": "New Folder",
        "files.newFile": "New File",
        "files.showHidden": "Show Hidden",
        "files.refresh": "Refresh",
        "files.downloadZip": "Download ZIP",
        "files.downloadZipTitle": (
            "Download this folder as a clean ZIP (excludes node_modules, .git, caches, .uploads, and .env by default)"
        ),
        "files.includeEnv": "Include .env",
        "files.includeEnvTitle": (
            "Opt in to include .env secret files in the ZIP archive"
        ),
        "files.actionZip": "ZIP",
        "files.actionZipTitle": "Download folder as ZIP",
        "files.upDir": "Up one folder",
        "files.editEnv": "Edit .env",
        "files.createEnvFromExample": "Create .env from .env.example",
        "files.envQuickHint": "Manage API keys safely in masked view",
        "files.envExampleHint": "Found .env.example — create a private .env (0600) in one click",
        "files.emptyDir": "This folder is empty.",
        "files.loading": "Loading...",
        "files.dropHint": "Drop files here to upload to this folder",
        "files.colName": "Name",
        "files.colSize": "Size",
        "files.colActions": "Actions",
        "files.actionOpen": "Open",
        "files.actionDownload": "Download",
        "files.actionRename": "Rename",
        "files.actionDelete": "Delete",
        "files.editorEmptyTitle": "No file selected",
        "files.editorEmptyBody": (
            "Choose a file on the left to inspect or edit plain text (up to 1 MiB), "
            "or open a .env file to configure API keys with masked values."
        ),
        "files.save": "Save",
        "files.saving": "Saving...",
        "files.saved": "Saved",
        "files.revert": "Revert",
        "files.close": "Close",
        "files.unsaved": "Unsaved changes",
        "files.lines": "lines",
        "files.modeMasked": "Masked Key-Value",
        "files.modeRaw": "Raw Text",
        "files.revealAll": "Reveal all",
        "files.hideAll": "Hide all",
        "files.reveal": "Reveal",
        "files.hide": "Hide",
        "files.addVar": "Add variable",
        "files.removeVar": "Remove",
        "files.keyPlaceholder": "KEY_NAME",
        "files.valuePlaceholder": "Secret value",
        "files.maskedNotice": (
            "Values are masked by default for safe screen-sharing."
        ),
        "files.envEmptyKv": "No key-value entries yet. Click Add variable or switch to Raw Text.",
        "files.gitignoreWarningTitle": "Security warning: this .env file is not ignored by Git!",
        "files.gitignoreWarningBody": (
            "If you commit now, your API keys or secrets could be pushed to GitHub."
        ),
        "files.gitignoreTrackedNote": (
            "Note: this file is already tracked by Git. Adding to .gitignore stops future untracked files; run git rm --cached in /shell to untrack it."
        ),
        "files.gitignoreFixBtn": "Add .env to .gitignore",
        "files.gitignoreFixing": "Adding...",
        "files.gitignoreFixed": "Added to .gitignore — Git now ignores this file.",
        "files.fallbackBinaryTitle": "Binary or non-UTF-8 file",
        "files.fallbackBinaryBody": (
            "This file contains binary data and cannot be edited as plain text."
        ),
        "files.fallbackLargeTitle": "File exceeds 1 MiB editor limit",
        "files.fallbackLargeBody": (
            "Files larger than 1 MiB cannot be opened in the browser editor. Download the file instead."
        ),
        "files.fallbackDownload": "Download file",
        "files.modalCancel": "Cancel",
        "files.modalConfirm": "Confirm",
        "files.modalDeleteTitle": "Confirm delete",
        "files.modalDeleteBodyFile": "Permanently delete this file? This cannot be undone.",
        "files.modalDeleteBodyDir": "Permanently delete this folder and everything inside it? This cannot be undone.",
        "files.modalDeleteBtn": "Delete permanently",
        "files.modalNewFolderTitle": "Create new folder",
        "files.modalNewFolderPlaceholder": "Folder name",
        "files.modalNewFolderBtn": "Create folder",
        "files.modalNewFileTitle": "Create new file",
        "files.modalNewFilePlaceholder": "File name (e.g. .env or notes.md)",
        "files.modalNewFileBtn": "Create file",
        "files.modalRenameTitle": "Rename item",
        "files.modalRenamePlaceholder": "New name",
        "files.modalRenameBtn": "Rename",
        "files.modalUnsavedTitle": "Unsaved changes",
        "files.modalUnsavedBody": "You have unsaved changes. Discard them and continue?",
        "files.modalDiscardBtn": "Discard changes",
        "files.statusUploaded": "Uploaded",
        "files.statusCreatedFolder": "Folder created",
        "files.statusCreatedEnv": "Created .env (0600) from .env.example",
        "files.statusRenamed": "Renamed",
        "files.statusDeleted": "Deleted",
        "files.errorGeneric": "Operation failed",
        "files.errorNetwork": "Network error — please try again",
        "studio.agentPaneAria": "Agent terminal",
        "studio.previewPaneAria": "Live app preview",
        "studio.agentFrameTitle": "Antigravity Agent (agy)",
        "studio.previewFrameTitle": "Live application preview",
        "studio.splitterAria": "Resize Agent and Preview panes",
        "studio.mobileTabsAria": "Switch between Agent and Preview",
        "studio.tabAgent": "Agent",
        "studio.tabPreview": "Preview",
        "studio.selectAppAria": "Select running app",
        "studio.noAppsOption": "No running apps",
        "studio.deepLinkOption": "Port {port} (starting or custom)",
        "studio.refresh": "Refresh",
        "studio.refreshing": "Refreshing...",
        "studio.refreshTitle": "Refresh running apps list",
        "studio.pathAria": "Preview path",
        "studio.pathPlaceholder": "/path?query",
        "studio.reload": "Reload",
        "studio.reloadTitle": "Reload preview",
        "studio.viewportAria": "Preview viewport size",
        "studio.viewportDesktop": "Desktop",
        "studio.viewportMobile": "Mobile",
        "studio.viewportDesktopTitle": "Full-width desktop preview",
        "studio.viewportMobileTitle": "Mobile preview frame (390×844)",
        "studio.openPreview": "Open Preview",
        "studio.openPreviewTitle": "Open proxied preview in a new tab",
        "studio.openDirect": "Open Direct",
        "studio.openDirectTitle": "Open directly on local host (http://127.0.0.1:<port>) in a new tab",
        "studio.emptyTitle": "No running app to preview yet",
        "studio.emptyBody": (
            "Ask agy on the left to start your dev server, then click Refresh "
            "to inspect your app live here."
        ),
        "studio.emptyRefresh": "Refresh Apps",
        "studio.emptyDashboard": "Back to Dashboard",
        "studio.loadError": (
            "Could not load running apps from /api/apps. Click Refresh to retry."
        ),
    },
    "th": {
        "page.dashboardTitle": "HolyGravity — แดชบอร์ด",
        "page.filesTitle": "HolyGravity — จัดการไฟล์",
        "page.studioTitle": "HolyGravity — สตูดิโอ",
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
        "upload.dropTitle": "วางไฟล์เพื่ออัปโหลด",
        "upload.dropHintAgy": (
            "รูปและวิดีโอจะแนบอัตโนมัติ ไฟล์อื่นจะแทรกเป็น @path"
        ),
        "upload.dropHintShell": (
            "บันทึกไฟล์ที่ /workspace/.uploads/ และวางพาธลงเทอร์มินัล"
        ),
        "upload.uploading": "กำลังอัปโหลด...",
        "upload.uploadedMedia": "แนบไฟล์เข้า agy แล้ว",
        "upload.uploadedFile": "แทรกพาธไฟล์แล้ว",
        "upload.uploadedShell": "บันทึกไฟล์ที่ /workspace/.uploads/ แล้ว",
        "upload.copyPath": "คัดลอกพาธ",
        "upload.copied": "คัดลอกแล้ว",
        "upload.reinsert": "แทรกอีกครั้ง",
        "upload.reinserted": "แทรกแล้ว",
        "upload.dismiss": "ปิด",
        "upload.errorGeneric": "อัปโหลดไม่สำเร็จ",
        "upload.errorTooLarge": (
            "ไฟล์ใหญ่เกินกำหนด (สูงสุด 25 MiB ต่อไฟล์, รวม 50 MiB)"
        ),
        "upload.errorAuth": "ต้องยืนยันตัวตนใหม่ กรุณารีเฟรชหน้าแล้วล็อกอินอีกครั้ง",
        "upload.errorCsrf": (
            "การอัปโหลดถูกบล็อกโดยระบบความปลอดภัย กรุณารีเฟรชแล้วลองใหม่"
        ),
        "upload.errorNetwork": "เกิดข้อผิดพลาดเครือข่ายระหว่างอัปโหลด",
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
        "checklist.summaryReady": "บริการหลักพร้อมใช้งานแล้ว",
        "checklist.summaryNeedsSetup": "ต้องตั้งค่าก่อนเริ่ม",
        "checklist.summaryChecking": "กำลังตรวจสอบบริการ...",
        "checklist.summaryError": "ตรวจสอบสถานะไม่สำเร็จ",
        "checklist.hide": "ซ่อน",
        "checklist.show": "แสดง",
        "checklist.recheck": "ตรวจสอบอีกครั้ง",
        "checklist.rechecking": "กำลังตรวจสอบ...",
        "checklist.copy": "คัดลอก",
        "checklist.copied": "คัดลอกแล้ว",
        "checklist.requiredTag": "จำเป็น",
        "checklist.optionalTag": "ไม่บังคับ",
        "checklist.loadError": (
            "ไม่สามารถโหลด /api/status ได้ กดตรวจสอบอีกครั้งเพื่อลองใหม่"
        ),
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
        "checklist.item.agy.name": "Antigravity (agy)",
        "checklist.item.agy.okOauth": "ล็อกอินผ่าน Google OAuth เรียบร้อยแล้ว",
        "checklist.item.agy.okApiKey": "ยืนยันตัวตนด้วย Gemini API key เรียบร้อยแล้ว",
        "checklist.item.agy.okAdc": (
            "ยืนยันตัวตนด้วย Application Default Credentials (ADC) เรียบร้อยแล้ว"
        ),
        "checklist.item.agy.missing": (
            "ยังไม่ได้ล็อกอิน เปิด /agy เลือก Google OAuth เปิดลิงก์ล็อกอินในเบราว์เซอร์ "
            "แล้วนำรหัสยืนยันกลับมาวางในเทอร์มินัล"
        ),
        "checklist.item.agy.corruptedRace": (
            'โทเคน OAuth เสียหาย ({"token": null} จากการรันซ้อน) ห้ามเปิด agy ซ้อน '
            "ให้ลบไฟล์โทเคนที่เสียใน /shell แล้วกลับไปล็อกอินใหม่ที่ /agy"
        ),
        "checklist.item.agy.corrupted": (
            "ไฟล์โทเคน OAuth อ่านไม่ได้หรือไม่ถูกต้อง ลบไฟล์ที่เสียใน /shell "
            "แล้วกลับไปล็อกอินใหม่ที่ /agy"
        ),
        "checklist.item.agy.expired": (
            "โทเคนหมดอายุและไม่มี refresh token กรุณาเปิด /agy เพื่อล็อกอินใหม่อีกครั้ง"
        ),
        "checklist.item.agy.missingGeminiKey": (
            'settings.json ตั้งค่า modelProvider: "gemini" แต่ยังไม่ได้ตั้ง GEMINI_API_KEY '
            "กรุณาเพิ่ม GEMINI_API_KEY หรือเปลี่ยน settings.json กลับไปใช้ OAuth"
        ),
        "checklist.item.agy.ignoredGeminiKey": (
            "มีการตั้งค่า GEMINI_API_KEY แต่ ~/.gemini/antigravity-cli/settings.json ยังไม่ได้ตั้ง "
            '"modelProvider": "gemini" เพิ่มค่าดังกล่าวเพื่อใช้ API key หรือล็อกอิน Google OAuth ที่ /agy'
        ),
        "checklist.item.agy.adcMissing": (
            "เปิดใช้งาน AGY_ADC_AUTH=true แล้ว แต่ไม่พบไฟล์ข้อมูลรับรอง ADC ที่ถูกต้อง "
            "กรุณาเตรียมไฟล์ JSON ที่ GOOGLE_APPLICATION_CREDENTIALS หรือ ~/.config/gcloud/application_default_credentials.json"
        ),
        "checklist.item.agy.permWarn": (
            "คำแนะนำ: สิทธิ์ไฟล์โทเคนเปิดกว้างเกินไป ควรรัน chmod 600 ~/.gemini/antigravity-cli/antigravity-oauth-token"
        ),
        "checklist.item.agy.mismatchWarn": (
            'คำแนะนำ: ระบบจะไม่ใช้ GEMINI_API_KEY จนกว่า settings.json จะตั้ง "modelProvider": "gemini"'
        ),
        "checklist.item.postgres.name": "ฐานข้อมูล PostgreSQL",
        "checklist.item.postgres.ok": (
            "พร้อมรับการเชื่อมต่อสำหรับแอปของคุณและ pgAdmin แล้ว"
        ),
        "checklist.item.postgres.unconfigured": (
            "ยังไม่ได้ตั้งค่า (ไม่ได้กำหนด PGHOST และ DATABASE_URL) เริ่มใช้งาน Core stack พร้อม PostgreSQL หากแอปต้องใช้ฐานข้อมูล"
        ),
        "checklist.item.postgres.starting": (
            "PostgreSQL กำลังเริ่มทำงาน รอสักครู่แล้วกดตรวจสอบอีกครั้ง"
        ),
        "checklist.item.postgres.unreachable": (
            "ไม่สามารถเชื่อมต่อ PostgreSQL ได้ ตรวจสอบว่าเซอร์วิส postgres ใน Docker Compose กำลังทำงานอยู่"
        ),
        "checklist.item.postgres.timeout": (
            "การตรวจสอบ PostgreSQL หมดเวลา ตรวจสอบสถานะคอนเทนเนอร์หรือกดตรวจสอบอีกครั้ง"
        ),
        "checklist.item.postgres.misconfigured": (
            "ค่าเชื่อมต่อ PostgreSQL (PGHOST, PGPORT หรือ DATABASE_URL) ไม่ถูกต้อง"
        ),
        "checklist.item.gh.name": "GitHub CLI (gh)",
        "checklist.item.gh.okEnv": "ยืนยันตัวตนผ่านตัวแปรสภาพแวดล้อมแล้ว",
        "checklist.item.gh.okHosts": "ยืนยันตัวตนแบบออฟไลน์ผ่าน hosts.yml แล้ว",
        "checklist.item.gh.keyring": (
            "พบบัญชีใน hosts.yml แต่โทเคนเก็บอยู่ใน keyring ของเครื่องโฮสต์ซึ่งคอนเทนเนอร์อ่านไม่ได้ "
            "กรุณารัน gh auth login ใน /shell"
        ),
        "checklist.item.gh.missing": (
            "ไม่บังคับ: ล็อกอินเพื่อ push โค้ดหรือสร้าง pull request จาก /shell"
        ),
        "checklist.item.gh.corrupted": (
            "ไฟล์ hosts.yml ของ gh อ่านไม่ได้หรือรูปแบบ YAML ไม่ถูกต้อง รัน gh auth login ใน /shell เพื่อสร้างใหม่"
        ),
        "checklist.item.git.name": "ชื่อผู้ใช้ Git",
        "checklist.item.git.ok": "ตั้งค่าชื่อและอีเมลผู้บันทึกโค้ดแบบถาวรแล้ว",
        "checklist.item.git.ephemeral": (
            "ใช้งานได้ในตอนนี้ แต่เก็บไว้นอก ~/.config/git/config และจะถูกรีเซ็ตเมื่อสร้างคอนเทนเนอร์ใหม่ "
            "แนะนำให้บันทึกลงไฟล์ถาวรใน /shell"
        ),
        "checklist.item.git.placeholder": (
            "กำลังใช้ค่าเริ่มต้นชั่วคราว (HolyGravity User) ตั้งชื่อและอีเมลจริงของคุณในไฟล์ Git config ถาวร "
            "เพื่อให้คงอยู่หลังสร้างคอนเทนเนอร์ใหม่"
        ),
        "checklist.item.git.missing": (
            "ยังไม่ได้ตั้งค่า user.name หรือ user.email ของ Git กรุณาตั้งค่าในไฟล์ Git config ถาวรก่อนทำการ commit"
        ),
        "checklist.item.git.error": (
            "ไม่สามารถอ่านการตั้งค่า Git ได้ ตรวจสอบไฟล์ตั้งค่าใน /shell"
        ),
        "checklist.item.docker.name": "Docker Socket",
        "checklist.item.docker.ok": "เชื่อมต่อ Docker daemon socket ได้แล้ว",
        "checklist.item.docker.unmounted": (
            "ไม่ได้เมานต์ Docker socket (ไม่บังคับ) เว็บแอปและพรีวิวภายในคอนเทนเนอร์ยังใช้งานได้ตามปกติ"
        ),
        "checklist.item.docker.permDenied": (
            "เมานต์ Docker socket แล้วแต่ไม่มีสิทธิ์เข้าถึง ตรวจสอบสิทธิ์กลุ่มของ socket หรือ log ตอนเริ่มคอนเทนเนอร์"
        ),
        "checklist.item.docker.external": (
            "กำลังใช้ DOCKER_HOST ภายนอก (ไม่ได้ตรวจสอบจากภายในคอนเทนเนอร์)"
        ),
        "checklist.item.docker.unreachable": (
            "พบ Docker socket แต่ daemon ไม่ตอบกลับ /_ping"
        ),
        "checklist.item.genericError": (
            "การตรวจสอบนี้เกิดข้อผิดพลาดที่ไม่คาดคิด กดตรวจสอบอีกครั้งเพื่อลองใหม่"
        ),
        "apps.title": "แอปที่กำลังรันอยู่",
        "apps.badgeReady": "พร้อมดูตัวอย่าง",
        "apps.countOne": "กำลังรัน 1 แอป",
        "apps.countMany": "กำลังรัน {n} แอป",
        "apps.refresh": "รีเฟรช",
        "apps.refreshing": "กำลังรีเฟรช...",
        "apps.emptyTitle": "ยังไม่พบเว็บแอปที่กำลังรันอยู่",
        "apps.emptyBody": (
            "สั่งให้ agy รัน dev server หรือแอป Docker แล้วลิงก์ดูตัวอย่างสดและสตูดิโอจะแสดงที่นี่"
        ),
        "apps.startAgy": "เริ่มคุยกับ AI (/agy)",
        "apps.emptyAction": "เปิดสตูดิโอ",
        "apps.studio": "สตูดิโอ",
        "apps.preview": "ดูตัวอย่าง",
        "apps.open": "เปิดตรง",
        "apps.openDirectTitle": "เปิดตรงผ่านพอร์ตบนเครื่องในแท็บใหม่",
        "apps.sourceContainer": "ในคอนเทนเนอร์",
        "apps.sourceDocker": "Docker แยกคอนเทนเนอร์",
        "apps.loadError": "ไม่สามารถโหลดรายการแอปที่กำลังรันจาก /api/apps ได้",
        "apps.retry": "ลองใหม่",
        "projects.title": "โปรเจกต์ & ย้อนเวลา (Time Machine)",
        "projects.badgeReady": "/workspace",
        "projects.emptyTitle": "โปรเจกต์และจุดเซฟของคุณจะแสดงที่นี่",
        "projects.emptyBody": (
            "เริ่มสร้างโปรเจกต์ใน /workspace ด้วย agy หรือเทอร์มินัล หรืออัปโหลดไฟล์ผ่านหน้าจัดการไฟล์"
        ),
        "projects.browseFiles": "เปิดหน้าไฟล์",
        "projects.openFiles": "ไฟล์",
        "projects.save": "บันทึกจุดเซฟ",
        "projects.saveCheckpoint": "บันทึกจุดเซฟ",
        "projects.saving": "กำลังบันทึก...",
        "projects.undo": "ย้อนกลับ",
        "projects.undoing": "กำลังย้อนกลับ...",
        "projects.redo": "ทำซ้ำ",
        "projects.redoing": "กำลังกู้คืน...",
        "projects.notePlaceholder": "โน้ตเพิ่มเติม (ไม่บังคับ)",
        "projects.timelineShow": "ไทม์ไลน์",
        "projects.timelineHide": "ซ่อนไทม์ไลน์",
        "projects.timelineLoading": "กำลังโหลดประวัติจุดบันทึก...",
        "projects.timelineEmpty": "ยังไม่มีจุดบันทึก",
        "projects.timelineError": "ไม่สามารถโหลดไทม์ไลน์ได้",
        "projects.restorePoint": "ย้อนกลับจุดนี้",
        "projects.restoring": "กำลังย้อนกลับ...",
        "projects.currentPoint": "ปัจจุบัน",
        "projects.statusUntracked": "ยังไม่มีจุดบันทึก",
        "projects.statusAllSaved": "บันทึกแล้ว",
        "projects.statusUnsaved": "มีการแก้ไขที่ยังไม่บันทึก",
        "projects.checkpointOne": "1 จุดบันทึก",
        "projects.checkpointMany": "{n} จุดบันทึก",
        "projects.latestLabel": "ล่าสุด:",
        "projects.env": "แก้ .env",
        "projects.envTitle": "เปิดแก้ไข .env แบบซ่อนความลับ",
        "projects.envExampleTitle": "สร้างไฟล์ .env จาก .env.example",
        "projects.zip": "โหลด ZIP",
        "projects.downloadZip": "ดาวน์โหลด ZIP",
        "projects.downloadZipTitle": (
            "ดาวน์โหลดโปรเจกต์เป็น ZIP แบบสะอาด (ไม่รวม node_modules, .git, แคช, .uploads และ .env โดยค่าเริ่มต้น)"
        ),
        "projects.includeEnv": "รวมไฟล์ .env",
        "projects.includeEnvTitle": (
            "เลือกเพื่อรวมไฟล์ความลับ .env ไว้ในไฟล์ ZIP"
        ),
        "projects.refresh": "รีเฟรช",
        "projects.loadError": "ไม่สามารถโหลดรายการโปรเจกต์จาก /workspace ได้",
        "projects.retry": "ลองใหม่",
        "projects.feedbackSaved": "บันทึกจุดเซฟเรียบร้อยแล้ว",
        "projects.feedbackNoChanges": "ไม่มีการเปลี่ยนแปลงใหม่ให้บันทึก",
        "projects.feedbackUndone": "ย้อนกลับเรียบร้อยแล้ว กดทำซ้ำได้หากต้องการกู้คืน",
        "projects.feedbackAlreadyTarget": "อยู่ที่จุดบันทึกนี้แล้ว",
        "projects.feedbackRedone": "กู้คืนงานก่อนย้อนกลับเรียบร้อยแล้ว",
        "projects.feedbackError": "ดำเนินการไม่สำเร็จ กรุณาลองใหม่อีกครั้ง",
        "projects.feedbackSecretsProtected": "ป้องกันไฟล์ความลับไม่ให้ถูกเก็บใน Git อัตโนมัติแล้ว",
        "files.title": "ไฟล์ในเวิร์กสเปซ",
        "files.subtitle": "เปิดดู /workspace อัปโหลดไฟล์ และแก้ไขไฟล์ตั้งค่าหรือ .env อย่างปลอดภัย",
        "files.uploadsShortcut": ".uploads",
        "files.uploadsShortcutTitle": "เปิดโฟลเดอร์ /workspace/.uploads",
        "files.upload": "อัปโหลด",
        "files.uploadTitle": "อัปโหลดไฟล์เข้าโฟลเดอร์นี้ (สูงสุด 25 MiB/ไฟล์, 50 MiB/ครั้ง)",
        "files.newFolder": "สร้างโฟลเดอร์",
        "files.newFile": "สร้างไฟล์",
        "files.showHidden": "แสดงไฟล์ซ่อน",
        "files.refresh": "รีเฟรช",
        "files.downloadZip": "ดาวน์โหลด ZIP",
        "files.downloadZipTitle": (
            "ดาวน์โหลดโฟลเดอร์นี้เป็น ZIP แบบสะอาด (ไม่รวม node_modules, .git, แคช, .uploads และ .env โดยค่าเริ่มต้น)"
        ),
        "files.includeEnv": "รวมไฟล์ .env",
        "files.includeEnvTitle": (
            "เลือกเพื่อรวมไฟล์ความลับ .env ไว้ในไฟล์ ZIP"
        ),
        "files.actionZip": "ZIP",
        "files.actionZipTitle": "ดาวน์โหลดโฟลเดอร์เป็น ZIP",
        "files.upDir": "ขึ้นโฟลเดอร์ก่อนหน้า",
        "files.editEnv": "แก้ไข .env",
        "files.createEnvFromExample": "สร้าง .env จาก .env.example",
        "files.envQuickHint": "จัดการ API key อย่างปลอดภัยด้วยโหมดซ่อนค่า",
        "files.envExampleHint": "พบไฟล์ .env.example — สร้างไฟล์ .env ส่วนตัว (สิทธิ์ 0600) ในคลิกเดียว",
        "files.emptyDir": "โฟลเดอร์นี้ยังว่างอยู่",
        "files.loading": "กำลังโหลด...",
        "files.dropHint": "วางไฟล์ที่นี่เพื่ออัปโหลดเข้าโฟลเดอร์นี้",
        "files.colName": "ชื่อ",
        "files.colSize": "ขนาด",
        "files.colActions": "การจัดการ",
        "files.actionOpen": "เปิด",
        "files.actionDownload": "ดาวน์โหลด",
        "files.actionRename": "เปลี่ยนชื่อ",
        "files.actionDelete": "ลบ",
        "files.editorEmptyTitle": "ยังไม่ได้เลือกไฟล์",
        "files.editorEmptyBody": (
            "เลือกไฟล์ทางซ้ายเพื่อดูหรือแก้ไขข้อความธรรมดา (ไม่เกิน 1 MiB) "
            "หรือเปิดไฟล์ .env เพื่อตั้งค่า API key โดยซ่อนค่าความลับไว้"
        ),
        "files.save": "บันทึก",
        "files.saving": "กำลังบันทึก...",
        "files.saved": "บันทึกแล้ว",
        "files.revert": "คืนค่าเดิม",
        "files.close": "ปิด",
        "files.unsaved": "มีการแก้ไขที่ยังไม่บันทึก",
        "files.lines": "บรรทัด",
        "files.modeMasked": "คีย์-ค่า (ซ่อนความลับ)",
        "files.modeRaw": "ข้อความดิบ",
        "files.revealAll": "แสดงทั้งหมด",
        "files.hideAll": "ซ่อนทั้งหมด",
        "files.reveal": "แสดง",
        "files.hide": "ซ่อน",
        "files.addVar": "เพิ่มตัวแปร",
        "files.removeVar": "ลบออก",
        "files.keyPlaceholder": "ชื่อตัวแปร",
        "files.valuePlaceholder": "ค่าความลับ",
        "files.maskedNotice": (
            "ซ่อนค่าความลับเป็นค่าเริ่มต้น เพื่อความปลอดภัยระหว่างแชร์หน้าจอ"
        ),
        "files.envEmptyKv": "ยังไม่มีรายการคีย์-ค่า กดเพิ่มตัวแปรหรือสลับไปโหมดข้อความดิบ",
        "files.gitignoreWarningTitle": "คำเตือนความปลอดภัย: ไฟล์ .env นี้ยังไม่ได้ถูกซ่อนใน .gitignore!",
        "files.gitignoreWarningBody": (
            "หากคุณ commit ตอนนี้ API key หรือรหัสลับอาจถูกส่งขึ้น GitHub โดยไม่ตั้งใจ"
        ),
        "files.gitignoreTrackedNote": (
            "หมายเหตุ: ไฟล์นี้ถูกติดตามใน Git อยู่แล้ว การเพิ่มลง .gitignore จะช่วยป้องกันไฟล์ใหม่ ให้รัน git rm --cached ใน /shell เพื่อเลิกติดตาม"
        ),
        "files.gitignoreFixBtn": "เพิ่ม .env ลง .gitignore",
        "files.gitignoreFixing": "กำลังเพิ่ม...",
        "files.gitignoreFixed": "เพิ่มลง .gitignore แล้ว — ตอนนี้ Git จะไม่ติดตามไฟล์นี้",
        "files.fallbackBinaryTitle": "ไฟล์ไบนารีหรือไม่ใช่ข้อความ UTF-8",
        "files.fallbackBinaryBody": (
            "ไฟล์นี้เป็นข้อมูลไบนารี ไม่สามารถเปิดแก้ไขเป็นข้อความธรรมดาได้"
        ),
        "files.fallbackLargeTitle": "ไฟล์ใหญ่เกินขีดจำกัด 1 MiB",
        "files.fallbackLargeBody": (
            "ไฟล์ที่มีขนาดเกิน 1 MiB ไม่สามารถแก้ไขในเบราว์เซอร์ได้ กรุณาดาวน์โหลดแทน"
        ),
        "files.fallbackDownload": "ดาวน์โหลดไฟล์",
        "files.modalCancel": "ยกเลิก",
        "files.modalConfirm": "ยืนยัน",
        "files.modalDeleteTitle": "ยืนยันการลบ",
        "files.modalDeleteBodyFile": "ลบไฟล์นี้ถาวรใช่หรือไม่? การกระทำนี้ไม่สามารถย้อนกลับได้",
        "files.modalDeleteBodyDir": "ลบโฟลเดอร์นี้และไฟล์ทั้งหมดข้างในถาวรใช่หรือไม่? การกระทำนี้ไม่สามารถย้อนกลับได้",
        "files.modalDeleteBtn": "ลบถาวร",
        "files.modalNewFolderTitle": "สร้างโฟลเดอร์ใหม่",
        "files.modalNewFolderPlaceholder": "ชื่อโฟลเดอร์",
        "files.modalNewFolderBtn": "สร้างโฟลเดอร์",
        "files.modalNewFileTitle": "สร้างไฟล์ใหม่",
        "files.modalNewFilePlaceholder": "ชื่อไฟล์ (เช่น .env หรือ notes.md)",
        "files.modalNewFileBtn": "สร้างไฟล์",
        "files.modalRenameTitle": "เปลี่ยนชื่อรายการ",
        "files.modalRenamePlaceholder": "ชื่อใหม่",
        "files.modalRenameBtn": "เปลี่ยนชื่อ",
        "files.modalUnsavedTitle": "มีการแก้ไขที่ยังไม่บันทึก",
        "files.modalUnsavedBody": "คุณมีการแก้ไขที่ยังไม่บันทึก ต้องการทิ้งการแก้ไขและทำต่อหรือไม่?",
        "files.modalDiscardBtn": "ทิ้งการแก้ไข",
        "files.statusUploaded": "อัปโหลดสำเร็จ",
        "files.statusCreatedFolder": "สร้างโฟลเดอร์แล้ว",
        "files.statusCreatedEnv": "สร้าง .env (0600) จาก .env.example แล้ว",
        "files.statusRenamed": "เปลี่ยนชื่อแล้ว",
        "files.statusDeleted": "ลบแล้ว",
        "files.errorGeneric": "ดำเนินการไม่สำเร็จ",
        "files.errorNetwork": "เกิดข้อผิดพลาดเครือข่าย กรุณาลองใหม่",
        "studio.agentPaneAria": "เทอร์มินัลเอเจนต์",
        "studio.previewPaneAria": "หน้าต่างดูตัวอย่างแอปสด",
        "studio.agentFrameTitle": "เอเจนต์ Antigravity (agy)",
        "studio.previewFrameTitle": "ดูตัวอย่างแอปพลิเคชันแบบสด",
        "studio.splitterAria": "ปรับขนาดหน้าต่างเอเจนต์และดูตัวอย่างสด",
        "studio.mobileTabsAria": "สลับระหว่างหน้าต่างเอเจนต์และดูตัวอย่าง",
        "studio.tabAgent": "เอเจนต์",
        "studio.tabPreview": "ดูตัวอย่าง",
        "studio.selectAppAria": "เลือกแอปที่กำลังรันอยู่",
        "studio.noAppsOption": "ยังไม่มีแอปที่กำลังรัน",
        "studio.deepLinkOption": "พอร์ต {port} (กำลังเริ่มหรือกำหนดเอง)",
        "studio.refresh": "รีเฟรช",
        "studio.refreshing": "กำลังรีเฟรช...",
        "studio.refreshTitle": "รีเฟรชรายการแอปที่กำลังรันอยู่",
        "studio.pathAria": "พาธสำหรับดูตัวอย่าง",
        "studio.pathPlaceholder": "/พาธ?พารามิเตอร์",
        "studio.reload": "โหลดใหม่",
        "studio.reloadTitle": "โหลดหน้าตัวอย่างใหม่",
        "studio.viewportAria": "ขนาดหน้าจอตัวอย่าง",
        "studio.viewportDesktop": "เดสก์ท็อป",
        "studio.viewportMobile": "มือถือ",
        "studio.viewportDesktopTitle": "ดูตัวอย่างแบบเต็มจอเดสก์ท็อป",
        "studio.viewportMobileTitle": "ดูตัวอย่างกรอบมือถือ (390×844)",
        "studio.openPreview": "เปิดพรีวิว",
        "studio.openPreviewTitle": "เปิดหน้าตัวอย่างผ่านพร็อกซีในแท็บใหม่",
        "studio.openDirect": "เปิดตรง",
        "studio.openDirectTitle": "เปิดตรงผ่านพอร์ตบนเครื่อง (http://127.0.0.1:<port>) ในแท็บใหม่",
        "studio.emptyTitle": "ยังไม่มีแอปที่กำลังรันให้ดูตัวอย่าง",
        "studio.emptyBody": (
            "สั่งให้ agy ทางซ้ายช่วยเริ่มรัน dev server แล้วกดรีเฟรช "
            "เพื่อดูตัวอย่างแอปแบบสดที่นี่"
        ),
        "studio.emptyRefresh": "รีเฟรชรายการแอป",
        "studio.emptyDashboard": "กลับไปหน้าแดชบอร์ด",
        "studio.loadError": (
            "ไม่สามารถโหลดรายการแอปจาก /api/apps ได้ กดรีเฟรชเพื่อลองใหม่"
        ),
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
