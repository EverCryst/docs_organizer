import os
import shutil
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk
import ctypes
import webbrowser
import sys

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class StartScreen:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Выбор директории")
        try:
            icon_ico = resource_path('icon_main.ico')
            icon_png = resource_path('icon_main.png')
            
            self.root.iconbitmap(icon_ico)
            img = tk.PhotoImage(file=icon_png)
            self.root.iconphoto(True, img)
        except Exception:
            pass
        self.docs_dir = None
        self.config_file = os.path.join(os.getcwd(), ".config")

        ttk.Label(self.root, text="Выберите директорию для сохранения документов:").pack(pady=10)
        self.dir_entry = ttk.Entry(self.root, width=50)
        self.dir_entry.pack(pady=5)
        self._load_last_dir()
        ttk.Button(self.root, text="Обзор", command=self._choose_dir).pack(pady=5)
        ttk.Button(self.root, text="Продолжить", command=self._proceed).pack(pady=10)

    def _load_last_dir(self):
        if os.path.exists(self.config_file):
            try:
                ctypes.windll.kernel32.SetFileAttributesW(self.config_file, 128)
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.dir_entry.insert(0, f.read().strip())
                ctypes.windll.kernel32.SetFileAttributesW(self.config_file, 2)
            except:
                pass

    def _choose_dir(self):
        dir_path = filedialog.askdirectory()
        if dir_path:
            self.dir_entry.delete(0, tk.END)
            self.dir_entry.insert(0, dir_path)

    def _proceed(self):
        self.docs_dir = self.dir_entry.get().strip()
        if not self.docs_dir:
            messagebox.showerror("Ошибка", "Выберите директорию")
            return
        if not os.path.isdir(self.docs_dir):
            messagebox.showerror("Ошибка", "Директория не существует")
            return
        try:
            if os.path.exists(self.config_file):
                ctypes.windll.kernel32.SetFileAttributesW(self.config_file, 128)
            with open(self.config_file, 'w', encoding='utf-8') as f:
                f.write(self.docs_dir)
            ctypes.windll.kernel32.SetFileAttributesW(self.config_file, 2)
        except Exception as e:
            messagebox.showwarning("Предупреждение", f"Не удалось сохранить настройки: {e}")
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        return self.docs_dir


class ImageOrganizerApp:
    DOC_TYPES = [
        "паспорт",
        "приписное 1",
        "приписное 2",
        "прописка",
        "реквизиты",
        "СНИЛС",
        "электронная трудовая книжка 1",
        "электронная трудовая книжка 2",
        "ИНН"
    ]

    def __init__(self, docs_dir):
        self.docs_dir = docs_dir
        self.root = tk.Tk()
        self.root.title("JPEG Organizer")
        try:
            self.root.iconbitmap('icon_main.ico')
            self.root.iconphoto(True, tk.PhotoImage(file="icon_main.png"))
        except:
            pass

        self.jpeg_root = os.path.join(os.getcwd(), "jpeg")
        self.pdf_root = os.path.join(os.getcwd(), "pdf")

        os.makedirs(self.jpeg_root, exist_ok=True)
        os.makedirs(self.pdf_root, exist_ok=True)

        self.files = []
        self.current_image = None
        self.zoom_factor = 1.0
        self.offset_x = 0
        self.offset_y = 0

        self._build_ui()
        self._scan_images()

    def _build_ui(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Помощь", menu=help_menu)
        help_menu.add_command(label="О программе", command=self._show_about)
        help_menu.add_command(label="Личка", command=self._show_contact)

        left = ttk.Frame(self.root)
        left.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

        self.tree = ttk.Treeview(left, columns=("name",), show="tree", height=25)
        self.tree.pack(side=tk.LEFT, fill=tk.Y)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        scrollbar = ttk.Scrollbar(left, orient=tk.VERTICAL, command=self.tree.yview)
        scrollbar.pack(side=tk.LEFT, fill=tk.Y)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.thumbnails = []

        right = ttk.Frame(self.root)
        right.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)

        self.preview_canvas = tk.Canvas(right, width=400, height=400, bg="gray")
        self.preview_canvas.pack(pady=5)
        self.preview_canvas.bind("<MouseWheel>", self._on_zoom)
        self.preview_canvas.bind("<ButtonPress-1>", self._start_pan)
        self.preview_canvas.bind("<B1-Motion>", self._pan)
        self.preview_canvas.bind("<ButtonRelease-1>", self._end_pan)

        zoom_frame = ttk.Frame(right)
        zoom_frame.pack(pady=5)
        ttk.Button(zoom_frame, text="+", command=self._zoom_in).pack(side=tk.LEFT, padx=2)
        ttk.Button(zoom_frame, text="-", command=self._zoom_out).pack(side=tk.LEFT, padx=2)
        ttk.Button(zoom_frame, text="1:1", command=self._reset_zoom).pack(side=tk.LEFT, padx=2)
        ttk.Button(zoom_frame, text="Центр", command=self._center_image).pack(side=tk.LEFT, padx=2)

        form = ttk.Frame(right)
        form.pack(pady=10, fill=tk.X)

        ttk.Label(form, text="ФИО:").grid(row=0, column=0, sticky=tk.W)
        self.name_entry = ttk.Entry(form, width=40)
        self.name_entry.grid(row=0, column=1, padx=5, pady=2)
        self._add_clipboard_shortcuts(self.name_entry)

        ttk.Label(form, text="Документ:").grid(row=1, column=0, sticky=tk.W)
        self.doc_combo = ttk.Combobox(form, values=self.DOC_TYPES, state="readonly")
        self.doc_combo.grid(row=1, column=1, padx=5, pady=2)

        button_frame = ttk.Frame(right)
        button_frame.pack(pady=10)

        self.done_button = ttk.Button(button_frame, text="Готово", command=self._on_done)
        self.done_button.pack(side=tk.LEFT, padx=5)

        self.refresh_button = ttk.Button(button_frame, text="Обновить", command=self._on_refresh)
        self.refresh_button.pack(side=tk.LEFT, padx=5)

        self.convert_button = ttk.Button(button_frame, text="Конвертировать PDF", command=self._on_convert_pdf)
        self.convert_button.pack(side=tk.LEFT, padx=5)

        settings_button = ttk.Button(self.root, text="Настройки", command=self._open_settings)
        settings_button.grid(row=1, column=1, sticky="se", padx=10, pady=10)

    def _scan_images(self):
        self.files.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.thumbnails.clear()

        for root, _, filenames in os.walk(self.jpeg_root):
            for fname in filenames:
                if fname.lower().endswith((".jpg", ".jpeg")):
                    full = os.path.join(root, fname)
                    rel = os.path.relpath(full, self.jpeg_root)
                    self.files.append(full)
                    try:
                        img = Image.open(full)
                        img.thumbnail((64, 64))
                        thumb = ImageTk.PhotoImage(img)
                    except Exception:
                        thumb = None
                    self.thumbnails.append(thumb)
                    if thumb:
                        self.tree.insert("", tk.END, text=rel, image=thumb)
                    else:
                        self.tree.insert("", tk.END, text=rel)

    def _on_select(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        item = sel[0]
        idx = list(self.tree.get_children()).index(item)
        path = self.files[idx]
        self._show_image(path)

    def _show_image(self, path):
        try:
            self.original_img = Image.open(path)
            self.offset_x = 0
            self.offset_y = 0
            self._update_preview()
        except Exception as e:
            self.preview_canvas.delete("all")
            self.preview_canvas.create_text(200, 200, text=f"Ошибка: {e}")

    def _update_preview(self):
        if not hasattr(self, 'original_img'):
            return
        img = self.original_img.copy()
        new_size = (int(img.width * self.zoom_factor), int(img.height * self.zoom_factor))
        img = img.resize(new_size, Image.LANCZOS)
        self.current_image = ImageTk.PhotoImage(img)
        self.preview_canvas.delete("all")
        self.preview_canvas.create_image(200 + self.offset_x, 200 + self.offset_y, image=self.current_image)

    def _on_zoom(self, event):
        if event.delta > 0:
            self.zoom_factor *= 1.1
        else:
            self.zoom_factor /= 1.1
        self.zoom_factor = max(0.1, min(5.0, self.zoom_factor))
        self._update_preview()

    def _zoom_in(self):
        self.zoom_factor *= 1.1
        self.zoom_factor = min(5.0, self.zoom_factor)
        self._update_preview()

    def _zoom_out(self):
        self.zoom_factor /= 1.1
        self.zoom_factor = max(0.1, self.zoom_factor)
        self._update_preview()

    def _reset_zoom(self):
        self.zoom_factor = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self._update_preview()

    def _center_image(self):
        self.offset_x = 0
        self.offset_y = 0
        self._update_preview()

    def _start_pan(self, event):
        self.pan_start_x = event.x
        self.pan_start_y = event.y

    def _pan(self, event):
        dx = event.x - self.pan_start_x
        dy = event.y - self.pan_start_y
        self.offset_x += dx
        self.offset_y += dy
        self.pan_start_x = event.x
        self.pan_start_y = event.y
        self._update_preview()

    def _end_pan(self, event):
        pass
    
    def _show_contact(self):
        webbrowser.open("https://vk.com/id378522526")

    def _show_about(self):
        about_text = """JPEG Organizer

Версия 1.0

Белов И.В. Методист СОП "Одесса" 
При поддержке tg: @INFIDE
Приложение для организации JPEG изображений,
конвертации PDF и управления документами.

Бесплатное ПО с открытым исходным кодом.
"""
        messagebox.showinfo("О программе", about_text)

    def _open_settings(self):
        new_dir = filedialog.askdirectory(title="Выберите новую директорию для сохранения")
        if new_dir:
            self.docs_dir = new_dir
            config_file = os.path.join(os.getcwd(), ".config")
            try:
                if os.path.exists(config_file):
                    ctypes.windll.kernel32.SetFileAttributesW(config_file, 128)
                with open(config_file, 'w', encoding='utf-8') as f:
                    f.write(self.docs_dir)
                ctypes.windll.kernel32.SetFileAttributesW(config_file, 2)
                messagebox.showinfo("Настройки", "Директория сохранена")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось сохранить: {e}")

    def _on_done(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Нет выбора", "Сначала выберите файл")
            return

        name = self.name_entry.get().strip()
        doc = self.doc_combo.get().strip()
        if not name:
            messagebox.showinfo("Ошибка", "Введите ФИО человека")
            return
        if not doc:
            messagebox.showinfo("Ошибка", "Выберите тип документа")
            return

        item = sel[0]
        idx = list(self.tree.get_children()).index(item)
        src = self.files[idx]

        dest_folder = os.path.join(self.docs_dir, name)
        os.makedirs(dest_folder, exist_ok=True)

        base, ext = os.path.splitext(os.path.basename(src))
        initials = self._make_initials(name)
        new_name = f"{initials}_{doc}{ext}"
        dest_path = os.path.join(dest_folder, new_name)

        counter = 1
        while os.path.exists(dest_path):
            dest_path = os.path.join(dest_folder, f"{initials}_{doc}_{counter}{ext}")
            counter += 1

        try:
            shutil.move(src, dest_path)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось переместить файл: {e}")
            return

        messagebox.showinfo("Готово", f"Файл перемещён: {dest_path}")
        self.tree.delete(item)
        self.files.pop(idx)
        self.thumbnails.pop(idx)
        self.preview_canvas.delete("all")

    def _on_refresh(self):
        self.preview_canvas.delete("all")
        for item in self.tree.selection():
            self.tree.selection_remove(item)
        self._scan_images()

    def _on_convert_pdf(self):
        import fitz
        import glob
        import io

        input_dir = "pdf"
        output_dir = "jpeg"

        pdf_files = glob.glob(os.path.join(input_dir, "*.pdf"))
        if not pdf_files:
            messagebox.showinfo("Нет PDF", "PDF файлы не найдены в папке pdf")
            return

        for pdf_path in pdf_files:
            pdf_name = os.path.splitext(os.path.basename(pdf_path))[0]
            pdf_output_dir = os.path.join(output_dir, pdf_name)

            pdf_document = fitz.open(pdf_path)
            if not os.path.exists(pdf_output_dir):
                os.makedirs(pdf_output_dir)

            for page_num in range(len(pdf_document)):
                page = pdf_document.load_page(page_num)
                pix = page.get_pixmap()
                img = Image.open(io.BytesIO(pix.tobytes()))
                output_path = os.path.join(pdf_output_dir, f"page_{page_num + 1}.jpg")
                img.save(output_path, "JPEG")

            pdf_document.close()
            try:
                os.remove(pdf_path)
            except Exception as e:
                print(f"Could not delete {pdf_path}: {e}")

        messagebox.showinfo("Готово", "PDF конвертированы в JPEG")
        self._scan_images()

    def _make_initials(self, fullname: str) -> str:
        parts = fullname.split()
        if not parts:
            return fullname
        last = parts[0]
        initials = "".join(p[0] + "." for p in parts[1:])
        return f"{last} {initials}".strip()

    def run(self):
        self.root.mainloop()

    def _add_clipboard_shortcuts(self, widget):
        def paste_text():
            try:
                text = self.root.clipboard_get()
                text = text.replace('\t', ' ')
                widget.insert(tk.INSERT, text)
            except tk.TclError:
                pass

        widget.bind("<Control-v>", lambda e: paste_text())
        widget.bind("<Control-V>", lambda e: paste_text())
        widget.bind("<Control-c>", lambda e: widget.event_generate("<<Copy>>"))
        widget.bind("<Control-C>", lambda e: widget.event_generate("<<Copy>>"))

        menu = tk.Menu(widget, tearoff=0)
        menu.add_command(label="Вставить", command=paste_text)
        menu.add_command(label="Копировать", command=lambda: widget.event_generate("<<Copy>>"))
        widget.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))


if __name__ == "__main__":
    start = StartScreen()
    docs_dir = start.run()
    if docs_dir:
        app = ImageOrganizerApp(docs_dir)
        app.run()
