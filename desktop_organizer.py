#!/usr/bin/env python3
"""桌面文件自动分类整理工具 - 按文件类型归类到文件夹"""
import os
import shutil
import sys
import json
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

# 文件分类规则
CATEGORIES = {
    "文档": [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
             ".txt", ".md", ".csv", ".json", ".xml", ".html", ".htm",
             ".odt", ".ods", ".odp", ".rtf", ".tex", ".log"],
    "图片": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".ico",
             ".webp", ".tiff", ".tif", ".psd", ".ai", ".eps", ".raw"],
    "视频": [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm",
             ".m4v", ".mpg", ".mpeg", ".3gp", ".ts"],
    "音频": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma",
             ".m4a", ".ape", ".alac", ".mid", ".midi"],
    "压缩包": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz",
              ".iso", ".dmg", ".pkg", ".deb", ".rpm"],
    "程序": [".exe", ".msi", ".bat", ".sh", ".py", ".js", ".ts",
             ".c", ".cpp", ".java", ".class", ".jar", ".dll", ".so"],
    "快捷方式": [".lnk", ".url", ".desktop"],
    "其他": []
}

# 颜色配置 - 每个类别一个颜色
CATEGORY_COLORS = {
    "文档": "#3498db",
    "图片": "#e74c3c",
    "视频": "#9b59b6",
    "音频": "#1abc9c",
    "压缩包": "#e67e22",
    "程序": "#2c3e50",
    "快捷方式": "#95a5a6",
    "其他": "#7f8c8d"
}

DESKTOP = Path.home() / "Desktop"
HISTORY_FILE = Path.home() / ".desktop_organizer_history.json"


def classify_file(filepath: Path):
    ext = filepath.suffix.lower()
    if filepath.is_dir():
        return None  # 不处理文件夹
    if filepath.name.startswith('.'):
        return None  # 跳过隐藏文件
    for cat, exts in CATEGORIES.items():
        if cat == "其他":
            continue
        if ext in exts:
            return cat
    return "其他"


def scan_desktop():
    """扫描桌面，返回 {分类: [文件路径列表]}"""
    result = {}
    if not DESKTOP.exists():
        return result
    for item in DESKTOP.iterdir():
        cat = classify_file(item)
        if cat:
            result.setdefault(cat, []).append(item)
    # 按文件名排序
    for cat in result:
        result[cat].sort(key=lambda p: p.name.lower())
    return result


def organize(classified, undo_history):
    """执行整理，返回 (成功数, 失败列表)"""
    success = 0
    failed = []
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    batch_id = str(len(undo_history))

    for cat, files in classified.items():
        dest_dir = DESKTOP / cat
        dest_dir.mkdir(exist_ok=True)
        for f in files:
            dest = dest_dir / f.name
            # 处理重名
            if dest.exists():
                stem, ext = os.path.splitext(f.name)
                dest = dest_dir / f"{stem}_{timestamp}_{success}{ext}"
            try:
                shutil.move(str(f), str(dest))
                undo_history[batch_id] = undo_history.get(batch_id, [])
                undo_history[batch_id].append({
                    "from": str(dest),
                    "to": str(f)
                })
                success += 1
            except OSError as e:
                failed.append((f.name, str(e)))
    return success, failed, batch_id


def undo_last(undo_history):
    if not undo_history:
        return 0, "没有可撤销的操作"
    last_key = max(undo_history.keys(), key=int)
    moves = undo_history.pop(last_key)
    count = 0
    failed = []
    for m in reversed(moves):
        try:
            shutil.move(m["from"], m["to"])
            count += 1
        except OSError as e:
            failed.append((Path(m["from"]).name, str(e)))
    # 清理空文件夹
    for cat in CATEGORIES:
        d = DESKTOP / cat
        if d.exists() and d.is_dir():
            try:
                if not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                pass
    return count, failed


def load_history():
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_history(h):
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(h, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


# ========== GUI ==========
class DesktopOrganizerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("桌面文件整理工具")
        self.root.geometry("850x620")
        self.root.resizable(True, True)
        self.root.minsize(700, 500)

        self.undo_history = load_history()
        self.classified = {}
        self.tree_items = {}  # tree item id -> filepath
        self.category_frames = {}

        self._build_ui()
        self._refresh()

    def _build_ui(self):
        # 顶部工具栏
        toolbar = ttk.Frame(self.root)
        toolbar.pack(fill=tk.X, padx=10, pady=(10, 5))

        ttk.Button(toolbar, text="刷新扫描", command=self._refresh).pack(side=tk.LEFT, padx=(0, 8))

        self.organize_btn = ttk.Button(
            toolbar, text="一键整理", command=self._do_organize, style="Accent.TButton")
        self.organize_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.undo_btn = ttk.Button(toolbar, text="撤销上次", command=self._do_undo)
        self.undo_btn.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)

        ttk.Label(toolbar, text="筛选:").pack(side=tk.LEFT, padx=(0, 4))
        self.filter_var = tk.StringVar(value="全部")
        filter_combo = ttk.Combobox(toolbar, textvariable=self.filter_var,
                                     values=["全部"] + list(CATEGORIES.keys()),
                                     state="readonly", width=10)
        filter_combo.pack(side=tk.LEFT)
        filter_combo.bind("<<ComboboxSelected>>", lambda e: self._render())

        # 统计栏
        self.stats_label = ttk.Label(self.root, text="")
        self.stats_label.pack(fill=tk.X, padx=10, pady=(0, 5))

        # 主区域：Canvas + Scrollbar
        canvas_frame = ttk.Frame(self.root)
        canvas_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.canvas = tk.Canvas(canvas_frame, bg="#f0f0f0", highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.scroll_frame = ttk.Frame(self.canvas)

        self.scroll_frame.bind("<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

        self.canvas_window = self.canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 鼠标滚轮支持
        def _on_mousewheel(event):
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.canvas.bind_all("<MouseWheel>", _on_mousewheel)

        # 让 canvas 内容宽度自适应
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(
            self.canvas_window, width=e.width))

        # 状态栏
        self.status = ttk.Label(self.root, text="就绪", relief=tk.SUNKEN, anchor=tk.W)
        self.status.pack(side=tk.BOTTOM, fill=tk.X)

    def _set_status(self, text):
        self.status.config(text=text)

    def _refresh(self):
        self._set_status("正在扫描桌面...")
        self.classified = scan_desktop()
        self.stats_label.config(text=self._stats_text())
        self._render()
        self._set_status(f"扫描完成 - 桌面: {DESKTOP}")

    def _stats_text(self):
        total = sum(len(v) for v in self.classified.values())
        parts = [f"共 {total} 个文件"]
        for cat in CATEGORIES:
            if cat in self.classified:
                parts.append(f"{cat}: {len(self.classified[cat])}")
        return "  |  ".join(parts)

    def _render(self):
        # 清空
        for w in self.scroll_frame.winfo_children():
            w.destroy()
        self.category_frames.clear()

        selected_cat = self.filter_var.get()

        categories_to_show = [selected_cat] if selected_cat != "全部" else [
            c for c in CATEGORIES if c in self.classified]

        for cat in categories_to_show:
            files = self.classified.get(cat, [])
            if not files:
                continue

            color = CATEGORY_COLORS.get(cat, "#7f8c8d")
            self._add_category_section(cat, files, color)

    def _add_category_section(self, cat, files, color):
        # 分类容器
        frame = ttk.LabelFrame(self.scroll_frame,
                               text=f"  {cat}  ({len(files)} 个文件)  ")
        frame.pack(fill=tk.X, padx=5, pady=4)
        self.category_frames[cat] = frame

        # 文件列表 (用 Text 展示，可选中)
        text_widget = tk.Text(frame, height=min(len(files), 8), wrap=tk.NONE,
                              font=("Microsoft YaHei UI", 9), bg="white",
                              relief=tk.FLAT, borderwidth=0,
                              state=tk.DISABLED, cursor="arrow")
        text_widget.pack(fill=tk.X, padx=2, pady=(0, 2))

        # 插入文件名，带颜色标签
        text_widget.config(state=tk.NORMAL)
        for f in files:
            tag = f"tag_{cat}_{f.stem}"
            text_widget.insert(tk.END, f"  {f.name}\n", tag)
            text_widget.tag_config(tag, foreground=color)
        text_widget.config(state=tk.DISABLED)

        # 底部小工具条
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X, padx=5, pady=(0, 5))

        ttk.Button(btn_frame, text=f"打开 {cat} 文件夹",
                   command=lambda c=cat: self._open_folder(DESKTOP / c)).pack(side=tk.LEFT)

    def _do_organize(self):
        if not self.classified:
            messagebox.showinfo("提示", "桌面上没有需要整理的文件")
            return

        total = sum(len(v) for v in self.classified.values())
        if not messagebox.askyesno("确认整理",
                                    f"将把 {total} 个文件按类型移动到对应文件夹中，确认继续？"):
            return

        self._set_status("正在整理...")
        self.root.update()

        success, failed, _ = organize(self.classified, self.undo_history)
        save_history(self.undo_history)

        msg = f"成功移动 {success} 个文件"
        if failed:
            msg += f"\n失败 {len(failed)} 个:\n" + "\n".join(
                f"  {name}: {err}" for name, err in failed)
        messagebox.showinfo("整理完成", msg)
        self._refresh()
        self._set_status(f"整理完成 - 移动了 {success} 个文件")

    def _do_undo(self):
        if not self.undo_history:
            messagebox.showinfo("提示", "没有可撤销的操作")
            return

        last_key = max(self.undo_history.keys(), key=int)
        count = len(self.undo_history[last_key])

        if not messagebox.askyesno("确认撤销", f"将撤销上次整理的 {count} 个文件移动，确认？"):
            return

        self._set_status("正在撤销...")
        self.root.update()

        undone, failed = undo_last(self.undo_history)
        save_history(self.undo_history)

        msg = f"成功还原 {undone} 个文件"
        if failed:
            msg += f"\n失败 {len(failed)} 个"
        messagebox.showinfo("撤销完成", msg)
        self._refresh()
        self._set_status(f"撤销完成 - 还原了 {undone} 个文件")

    def _open_folder(self, path):
        if path.exists():
            os.startfile(str(path))
        else:
            messagebox.showinfo("提示", "该文件夹尚不存在")

    # 支持窗口大小变化时 canvas 内容重新布局
    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.canvas_window, width=event.width)


def main():
    root = tk.Tk()

    # 设置样式
    style = ttk.Style()
    try:
        style.theme_use("clam")  # clam 在 Windows 上效果较好
    except tk.TclError:
        pass

    # 自定义 Accent 按钮样式 (蓝色突出)
    style.configure("Accent.TButton",
                    background="#3498db",
                    foreground="white",
                    font=("Microsoft YaHei UI", 9, "bold"))
    style.map("Accent.TButton",
              background=[("active", "#2980b9")])

    # 设置窗口图标 (可选)
    try:
        root.iconbitmap(default="")
    except Exception:
        pass

    app = DesktopOrganizerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
