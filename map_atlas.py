import os
import sys
import json
import base64
import io
import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, '_MEIPASS', BASE_DIR)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = BASE_DIR

SAVE_DIR = os.path.join(os.path.expanduser("~"), "Documents", "DnD_Map_Atlas")
os.makedirs(SAVE_DIR, exist_ok=True)

def resolve_asset(filename):
    if not filename:
        return ""
    if os.path.exists(filename):
        return filename
    for folder in (BASE_DIR, BUNDLE_DIR, SAVE_DIR, os.path.join(os.path.expanduser("~"), "Desktop")):
        p = os.path.join(folder, os.path.basename(filename))
        if os.path.exists(p):
            return p
    return os.path.join(BASE_DIR, filename)

try:
    from PIL import Image, ImageTk, ImageDraw
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

root = tk.Tk()
root.title("D&D — Интерактивный Атлас Карт (Офлайн)")
try:
    root.state("zoomed")
except Exception:
    root.attributes("-zoomed", True)

root.configure(bg="#111622")

# Полная замена стандартного пера Tkinter в заголовке окна и на панели задач
def apply_custom_window_icon():
    ico_file = resolve_asset("icon.ico")
    if os.path.exists(ico_file):
        try:
            root.iconbitmap(ico_file)
        except Exception:
            pass
    if HAS_PIL:
        for candidate in ("logo.png", "icon.png", "boss.png"):
            img_p = resolve_asset(candidate)
            if img_p and os.path.exists(img_p):
                try:
                    root.app_icon_photo = ImageTk.PhotoImage(Image.open(img_p).resize((64, 64)))
                    root.iconphoto(True, root.app_icon_photo)
                    break
                except Exception:
                    pass

apply_custom_window_icon()

screen_w = root.winfo_screenwidth()
screen_h = root.winfo_screenheight()

maps_data = [
    {"id": 1, "name": "Карта 1 (Старт)", "bg_b64": "", "tokens": []}
]
active_map_id = 1
next_map_id = 2
panel_visible = True
image_cache = {}
token_widgets = {}

def get_active_map():
    for m in maps_data:
        if m["id"] == active_map_id:
            return m
    return maps_data[0] if maps_data else None

def file_to_base64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")

def b64_to_photo(b64_str, size, kind="hero"):
    if not HAS_PIL or not b64_str:
        return None
    key = (hash(b64_str), size, kind)
    if key in image_cache:
        return image_cache[key]
    try:
        raw = base64.b64decode(b64_str)
        img = Image.open(io.BytesIO(raw)).convert("RGBA").resize(size, Image.LANCZOS)
        if kind in ("hero", "boss"):
            mask = Image.new("L", size, 0)
            draw = ImageDraw.Draw(mask)
            draw.ellipse((2, 2, size[0] - 2, size[1] - 2), fill=255)
            out = Image.new("RGBA", size, (0, 0, 0, 0))
            out.paste(img, (0, 0), mask)
            border = ImageDraw.Draw(out)
            border_col = (255, 59, 48, 255) if kind == "boss" else (212, 175, 55, 255)
            border.ellipse((2, 2, size[0] - 2, size[1] - 2), outline=border_col, width=4 if kind == "boss" else 3)
            img = out
        photo = ImageTk.PhotoImage(img)
        image_cache[key] = photo
        return photo
    except Exception:
        return None

top_bar = tk.Frame(root, bg="#18202c", bd=1, relief="raised")
top_bar.pack(side="top", fill="x")

tabs_bar = tk.Frame(root, bg="#121822", height=34)
tabs_bar.pack(side="top", fill="x")

canvas = tk.Canvas(root, bg="#0d1118", highlightthickness=0)
canvas.pack(side="top", fill="both", expand=True)

def render_tabs():
    for w in tabs_bar.winfo_children():
        w.destroy()
    for m in maps_data:
        is_act = (m["id"] == active_map_id)
        bg_c = "#d4af37" if is_act else "#222c3c"
        fg_c = "#111111" if is_act else "#dce4f0"
        btn = tk.Button(
            tabs_bar, text=m["name"], bg=bg_c, fg=fg_c,
            font=("Arial", 10, "bold" if is_act else "normal"),
            relief="flat", padx=12, pady=3,
            command=lambda mid=m["id"]: switch_map(mid)
        )
        btn.pack(side="left", padx=3, pady=3)
        btn.bind("<Double-Button-1>", lambda e, mid=m["id"]: rename_map_dialog(mid))

def switch_map(mid):
    global active_map_id
    active_map_id = mid
    render_tabs()
    render_board()

def render_board():
    canvas.delete("all")
    token_widgets.clear()
    m = get_active_map()
    if not m:
        return

    cw = canvas.winfo_width() or screen_w
    ch = canvas.winfo_height() or (screen_h - 80)

    if m.get("bg_b64"):
        bg_photo = b64_to_photo(m["bg_b64"], (cw, ch), kind="bg")
        if bg_photo:
            canvas.create_image(0, 0, image=bg_photo, anchor="nw", tag="bg_layer")
    else:
        canvas.create_text(
            cw // 2, ch // 2,
            text="1. Нажмите «🗺️ Фон карты» сверху, чтобы поставить локацию.\n"
                 "2. Добавляйте «🧙 Персонажей», «🐉 Боссов» и сколько угодно «🏰 Объектов» (пещеры, сундуки).\n"
                 "3. Правый клик по элементу — заменить картинку, изменить размер, переименовать или удалить.",
            font=("Arial", 13), fill="#7f8ea3", justify="center", tag="hint_text"
        )

    for t in m.get("tokens", []):
        if t.get("kind") == "object":
            draw_token_on_canvas(t)
    for t in m.get("tokens", []):
        if t.get("kind") != "object":
            draw_token_on_canvas(t)

def draw_token_on_canvas(t):
    tid = t["id"]
    x, y = t["x"], t["y"]
    kind = t.get("kind", "hero")
    sz = t.get("size", 120 if kind == "boss" else (110 if kind == "object" else 84))

    photo = b64_to_photo(t.get("img_b64", ""), (sz, sz), kind=kind)
    if photo:
        img_item = canvas.create_image(x, y, image=photo, tag=("token", f"tok_{tid}"))
    else:
        col = "#c0392b" if kind == "boss" else "#2980b9"
        img_item = canvas.create_oval(x - sz//2, y - sz//2, x + sz//2, y + sz//2, fill=col, outline="#d4af37", width=3, tag=("token", f"tok_{tid}"))

    txt_item = None
    if t.get("name", "").strip():
        txt_col = "#ff8a80" if kind == "boss" else "white"
        txt_item = canvas.create_text(x, y + (sz // 2) + 14, text=t["name"], font=("Arial", 10, "bold"), fill=txt_col, tag=("token", f"tok_{tid}"))

    token_widgets[tid] = {"img_item": img_item, "txt_item": txt_item, "data": t}
drag_state = {"tid": None, "x": 0, "y": 0}

def find_token_by_canvas_item(item_id):
    for tid, info in token_widgets.items():
        if item_id in (info["img_item"], info["txt_item"]):
            return tid
    return None

def on_mouse_down(event):
    clicked = canvas.find_closest(event.x, event.y)
    if not clicked:
        return
    tid = find_token_by_canvas_item(clicked[0])
    if tid is not None:
        drag_state["tid"] = tid
        drag_state["x"] = event.x
        drag_state["y"] = event.y
        info = token_widgets[tid]
        canvas.tag_raise(info["img_item"])
        if info["txt_item"]:
            canvas.tag_raise(info["txt_item"])

def on_mouse_drag(event):
    tid = drag_state["tid"]
    if tid is None or tid not in token_widgets:
        return
    dx = event.x - drag_state["x"]
    dy = event.y - drag_state["y"]
    drag_state["x"] = event.x
    drag_state["y"] = event.y
    info = token_widgets[tid]
    canvas.move(info["img_item"], dx, dy)
    if info["txt_item"]:
        canvas.move(info["txt_item"], dx, dy)
    info["data"]["x"] += dx
    info["data"]["y"] += dy

def on_mouse_up(event):
    drag_state["tid"] = None

def on_right_click(event):
    clicked = canvas.find_closest(event.x, event.y)
    if not clicked:
        return
    tid = find_token_by_canvas_item(clicked[0])
    if tid is None:
        return

    menu = tk.Menu(root, tearoff=0, bg="#1e2736", fg="white", font=("Arial", 10))
    menu.add_command(label="🖼️ Заменить картинку", command=lambda: replace_token_image(tid))
    menu.add_command(label="✏️ Переименовать / подпись", command=lambda: rename_token(tid))
    menu.add_command(label="🔍 Увеличить размер (+)", command=lambda: resize_token(tid, 25))
    menu.add_command(label="🔎 Уменьшить размер (-)", command=lambda: resize_token(tid, -25))
    menu.add_separator()
    menu.add_command(label="🗑️ Удалить с карты", command=lambda: delete_token(tid))
    menu.tk_popup(event.x_root, event.y_root)

canvas.bind("<ButtonPress-1>", on_mouse_down)
canvas.bind("<B1-Motion>", on_mouse_drag)
canvas.bind("<ButtonRelease-1>", on_mouse_up)
canvas.bind("<ButtonPress-3>", on_right_click)
canvas.bind("<ButtonPress-2>", on_right_click)


def replace_token_image(tid):
    path = filedialog.askopenfilename(title="Выбрать новую картинку", filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp")])
    if not path:
        return
    token_widgets[tid]["data"]["img_b64"] = file_to_base64(path)
    render_board()

def rename_token(tid):
    cur_name = token_widgets[tid]["data"]["name"]
    new_name = simpledialog.askstring("Подпись", "Новое имя (оставьте пустым, чтобы скрыть текст):", initialvalue=cur_name, parent=root)
    if new_name is not None:
        token_widgets[tid]["data"]["name"] = new_name.strip()
        render_board()

def resize_token(tid, delta):
    t = token_widgets[tid]["data"]
    cur = t.get("size", 110)
    t["size"] = max(40, min(450, cur + delta))
    render_board()

def delete_token(tid):
    m = get_active_map()
    m["tokens"] = [t for t in m["tokens"] if t["id"] != tid]
    render_board()

def add_new_map():
    global active_map_id, next_map_id
    name = simpledialog.askstring("Новая карта", "Название локации:", initialvalue=f"Карта {len(maps_data) + 1}", parent=root)
    if not name or not name.strip():
        return
    new_m = {"id": next_map_id, "name": name.strip(), "bg_b64": "", "tokens": []}
    next_map_id += 1
    maps_data.append(new_m)
    active_map_id = new_m["id"]
    render_tabs()
    render_board()

def rename_map_dialog(mid):
    for m in maps_data:
        if m["id"] == mid:
            n = simpledialog.askstring("Название карты", "Введите новое название:", initialvalue=m["name"], parent=root)
            if n and n.strip():
                m["name"] = n.strip()
                render_tabs()
            break

def delete_current_map():
    global active_map_id
    if len(maps_data) <= 1:
        messagebox.showwarning("Внимание", "Нельзя удалить единственную карту!")
        return
    if not messagebox.askyesno("Удаление", "Удалить текущую карту?"):
        return
    maps_data[:] = [m for m in maps_data if m["id"] != active_map_id]
    active_map_id = maps_data[0]["id"]
    render_tabs()
    render_board()

def change_map_bg():
    path = filedialog.askopenfilename(title="Выбрать картинку карты", filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp")])
    if not path:
        return
    get_active_map()["bg_b64"] = file_to_base64(path)
    render_board()

def add_entity_token(kind):
    path = filedialog.askopenfilename(title="Выбрать картинку", filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp")])
    if not path:
        return
    default_name = os.path.splitext(os.path.basename(path))[0]
    prompt_txt = "Имя Босса:" if kind == "boss" else ("Название объекта (Пещера и др., можно пустым):" if kind == "object" else "Имя персонажа:")
    name = simpledialog.askstring("Подпись", prompt_txt, initialvalue="" if kind == "object" else default_name, parent=root)
    if name is None:
        return
    m = get_active_map()
    sz = 120 if kind == "boss" else (110 if kind == "object" else 84)
    m["tokens"].append({
        "id": f"t_{len(m['tokens'])}_{os.urandom(3).hex()}",
        "kind": kind,
        "size": sz,
        "name": name.strip(),
        "img_b64": file_to_base64(path),
        "x": 180 + (len(m["tokens"]) * 45) % 450,
        "y": 180 + (len(m["tokens"]) * 35) % 300
    })
    render_board()

def open_transfer_window():
    cur = get_active_map()
    movable = [t for t in cur["tokens"] if t.get("kind", "hero") != "object"]
    if not movable:
        messagebox.showinfo("Перенос", "На текущей карте нет персонажей или боссов для переноса!")
        return
    if len(maps_data) < 2:
        messagebox.showinfo("Перенос", "Сначала создайте вторую карту кнопкой «➕ Карта»!")
        return

    win = tk.Toplevel(root)
    win.title("🚀 Перенести отряд на другую карту")
    win.geometry("360x360")
    win.configure(bg="#18202c")
    win.attributes("-topmost", True)
    if hasattr(root, "app_icon_photo"):
        try:
            win.iconphoto(False, root.app_icon_photo)
        except Exception:
            pass

    tk.Label(win, text="Выберите тех, кто переходит на следующую карту:", bg="#18202c", fg="#f1c40f", font=("Arial", 10, "bold")).pack(pady=8)
    vars_list = []
    for t in movable:
        v = tk.BooleanVar(value=True)
        prefix = "🐉 " if t.get("kind") == "boss" else "🧙 "
        tk.Checkbutton(win, text=prefix + (t["name"] or "Без имени"), variable=v, bg="#18202c", fg="white", selectcolor="#263347", font=("Arial", 10)).pack(anchor="w", padx=25)
        vars_list.append((t, v))

    tk.Label(win, text="Куда перенести:", bg="#18202c", fg="#f1c40f", font=("Arial", 10, "bold")).pack(pady=(12, 4))
    other_maps = [m for m in maps_data if m["id"] != cur["id"]]
    target_var = tk.StringVar(value=other_maps[0]["name"])
    tk.OptionMenu(win, target_var, *[m["name"] for m in other_maps]).pack(pady=4)

    def do_move():
        target_m = next((m for m in other_maps if m["name"] == target_var.get()), None)
        if not target_m:
            return
        moving = [t for t, v in vars_list if v.get()]
        moving_ids = {t["id"] for t in moving}
        cur["tokens"] = [t for t in cur["tokens"] if t["id"] not in moving_ids]
        for idx, t in enumerate(moving):
            t["x"] = 180 + idx * 55
            t["y"] = 180 + idx * 35
            target_m["tokens"].append(t)
        win.destroy()
        switch_map(target_m["id"])

    tk.Button(win, text="🚀 Перенести", bg="#27ae60", fg="white", font=("Arial", 10, "bold"), command=do_move, width=16).pack(pady=15)

def save_atlas_json():
    path = filedialog.asksaveasfilename(title="Сохранить атлас карт", initialdir=SAVE_DIR, initialfile="Атлас_Карт.json", defaultextension=".json", filetypes=[("Атлас D&D (*.json)", "*.json")])
    if not path:
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"maps": maps_data, "active_map_id": active_map_id, "next_map_id": next_map_id}, f, ensure_ascii=False)
    messagebox.showinfo("Сохранено", f"💾 Весь атлас (все карты и портреты) сохранён в 1 файл:\n{os.path.basename(path)}")

def load_atlas_json():
    global maps_data, active_map_id, next_map_id
    path = filedialog.askopenfilename(title="Загрузить атлас карт", initialdir=SAVE_DIR, filetypes=[("Атлас D&D (*.json)", "*.json")])
    if not path:
        return
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if data.get("maps"):
        maps_data = data["maps"]
        active_map_id = data.get("active_map_id", maps_data[0]["id"])
        next_map_id = data.get("next_map_id", len(maps_data) + 1)
        image_cache.clear()
        render_tabs()
        render_board()

mini_bar = tk.Frame(root, bg="#18202c", bd=1, relief="solid")
tk.Button(mini_bar, text="🚀 Перенести отряд на карту", bg="#7d3c98", fg="white", font=("Arial", 9, "bold"), command=open_transfer_window).pack(side="left", padx=4, pady=3)
tk.Button(mini_bar, text="👁️ Вернуть панель (Tab)", bg="#d35400", fg="white", font=("Arial", 9, "bold"), command=lambda: toggle_slideshow_mode()).pack(side="left", padx=4, pady=3)

def toggle_slideshow_mode(event=None):
    global panel_visible
    if panel_visible:
        top_bar.pack_forget()
        tabs_bar.pack_forget()
        mini_bar.place(x=screen_w - 375, y=8)
        panel_visible = False
    else:
        mini_bar.place_forget()
        canvas.pack_forget()
        top_bar.pack(side="top", fill="x")
        tabs_bar.pack(side="top", fill="x")
        canvas.pack(side="top", fill="both", expand=True)
        panel_visible = True
    root.after(50, render_board)

tk.Button(top_bar, text="➕ Карта", bg="#1e7e48", fg="white", font=("Arial", 9, "bold"), command=add_new_map).pack(side="left", padx=4, pady=5)
tk.Button(top_bar, text="🗺️ Фон карты", bg="#235c8a", fg="white", font=("Arial", 9, "bold"), command=change_map_bg).pack(side="left", padx=4, pady=5)
tk.Button(top_bar, text="🧙 Персонаж", bg="#235c8a", fg="white", font=("Arial", 9, "bold"), command=lambda: add_entity_token("hero")).pack(side="left", padx=4, pady=5)
tk.Button(top_bar, text="🐉 Босс", bg="#922b21", fg="white", font=("Arial", 9, "bold"), command=lambda: add_entity_token("boss")).pack(side="left", padx=4, pady=5)
tk.Button(top_bar, text="🏰 Объект (Пещера и др.)", bg="#117864", fg="white", font=("Arial", 9, "bold"), command=lambda: add_entity_token("object")).pack(side="left", padx=4, pady=5)
tk.Button(top_bar, text="🚀 Перенести отряд", bg="#7d3c98", fg="white", font=("Arial", 9, "bold"), command=open_transfer_window).pack(side="left", padx=4, pady=5)
tk.Button(top_bar, text="🗑️ Удалить карту", bg="#7f8c8d", fg="white", font=("Arial", 9, "bold"), command=delete_current_map).pack(side="left", padx=4, pady=5)

tk.Button(top_bar, text="🏠 В меню", bg="#c0392b", fg="white", font=("Arial", 9, "bold"), command=lambda: os._exit(0)).pack(side="right", padx=6, pady=5)
tk.Button(top_bar, text="👁️ Слайд-шоу (Tab)", bg="#d35400", fg="white", font=("Arial", 9, "bold"), command=toggle_slideshow_mode).pack(side="right", padx=4, pady=5)
tk.Button(top_bar, text="📂 Загрузить", bg="#2c3e50", fg="white", font=("Arial", 9, "bold"), command=load_atlas_json).pack(side="right", padx=4, pady=5)
tk.Button(top_bar, text="💾 Сохранить", bg="#2c3e50", fg="white", font=("Arial", 9, "bold"), command=save_atlas_json).pack(side="right", padx=4, pady=5)

root.bind("<Tab>", toggle_slideshow_mode)
root.bind("<Escape>", lambda e: os._exit(0))

render_tabs()
root.after(100, render_board)
root.mainloop()
