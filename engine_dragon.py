import random
import time
import os
import sys
import json
import tkinter as tk
from tkinter import messagebox, filedialog
try:
    import winsound
except ImportError:
    winsound = None
import subprocess

def play_wav_crossplatform(filepath):
    if not filepath or not os.path.exists(filepath):
        return
    if winsound:
        winsound.PlaySound(filepath, winsound.SND_FILENAME | winsound.SND_ASYNC)
    elif sys.platform == "darwin":  # macOS
        subprocess.Popen(["afplay", filepath])
    else:  # Linux
        for player in ("paplay", "aplay"):
            try:
                subprocess.Popen([player, filepath])
                break
            except Exception:
                pass


# ==========================================
# ЧАСТЬ 1. ПУТИ WINDOWS И ПОСТОЯННАЯ ПАПКА СОХРАНЕНИЙ
# ==========================================
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, '_MEIPASS', BASE_DIR)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = BASE_DIR

# Для engine_dragon.py -> DnD_Master_Dragon (для engine_greek.py замени на DnD_Master_Greek)
SAVE_DIR = os.path.join(os.path.expanduser("~"), "Documents", "DnD_Master_Dragon")
os.makedirs(SAVE_DIR, exist_ok=True)

def resolve_asset(filename):
    if not filename or filename == "Стандартная":
        return ""
    if os.path.exists(filename):
        return filename
    for folder in (BASE_DIR, BUNDLE_DIR, SAVE_DIR, os.path.join(os.path.expanduser("~"), "Desktop")):
        p = os.path.join(folder, os.path.basename(filename))
        if os.path.exists(p):
            return p
    return os.path.join(BASE_DIR, filename)

MAP_PATH = resolve_asset("map.png")
BOSS_PATH = resolve_asset("boss.png")
LIGHT_PATH = resolve_asset("lightning.png")

root = tk.Tk()
root.title("D&D — Системный Мастер")
try:
    root.state("zoomed")
except Exception:
    root.attributes("-zoomed", True)

root.attributes("-topmost", True)

screen_width = root.winfo_screenwidth()
screen_height = root.winfo_screenheight()
try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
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
if HAS_PIL and os.path.exists(MAP_PATH):
    bg_image = Image.open(MAP_PATH).resize((screen_width, screen_height))
    root.bg_photo = ImageTk.PhotoImage(bg_image)
    canvas = tk.Canvas(root, width=screen_width, height=screen_height, highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    canvas.create_image(0, 0, image=root.bg_photo, anchor="nw", tag="bg_layer")
else:
    canvas = tk.Canvas(root, width=screen_width, height=screen_height, bg="#1e3f20", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

boss_x = int(screen_width * 0.3)
boss_y = int(screen_height * 0.42)
hero_x = int(screen_width * 0.55)
hero_y = int(screen_height * 0.75)

if HAS_PIL and os.path.exists(BOSS_PATH):
    boss_img = Image.open(BOSS_PATH).resize((220, 220))
    root.boss_photo = ImageTk.PhotoImage(boss_img)
    boss_id = canvas.create_image(boss_x, boss_y, image=root.boss_photo)

    vlad_base_path = resolve_asset("Влад Разрушитель.png")
    if os.path.exists(vlad_base_path):
        vlad_init_img = Image.open(vlad_base_path).resize((130, 130))
        root.vlad_blank = ImageTk.PhotoImage(vlad_init_img)
        hero_id = canvas.create_image(hero_x, hero_y, image=root.vlad_blank)
    else:
        hero_id = canvas.create_text(hero_x, hero_y, text="⚔️ ВЛАД РАЗРУШИТЕЛЬ", font=("Arial", 18, "bold"), fill="#e74c3c")
else:
    boss_id = canvas.create_text(boss_x, boss_y, text="🐉 ДРАКОН\nЗЕЛЕНОВОЛОСЫЙ", font=("Arial", 24, "bold"), fill="#2ecc71")
    hero_id = canvas.create_text(hero_x, hero_y, text="⚔️ ВЛАД РАЗРУШИТЕЛЬ", font=("Arial", 18, "bold"), fill="#e74c3c")

canvas.create_text(hero_x, hero_y + 80, text="⚔️ Пользователь Разрушитель (Мастер)", font=("Arial", 11, "bold"), fill="white", tag="vlad_name_text")
canvas.create_text(boss_x, boss_y + 130, text="🐉 Дракон Зеленоволосый (Босс)", font=("Arial", 12, "bold"), fill="#ff3333", tag="boss_name_text")

damage_text_id = canvas.create_text(int(screen_width * 0.45), int(screen_height * 0.15), text="", font=("Arial", 36, "bold"), fill="#ff3333")
fx_photos = {}
SKIP_NEXT_TURN = set()      # Список игроков, которые пожертвовали ход ради друга и пропускают следующий раунд
MASTER_HELP_COUNT = 0       # Счётчик помощи Мастера (если помогал слишком часто — поражение!)

def play_audio(action):
    try:
        sound_file = None
        if action in ["Меч", "Попадание"]: sound_file = "sword.wav"
        elif action == "Лук": sound_file = "bow.wav"
        elif action == "Посох": sound_file = "staff.wav"
        elif action == "Велосипед": sound_file = "bike.wav"
        elif action in ["Магия", "Сила Магии", "Крит", "Палочка Хаоса"]: sound_file = "magic.wav"

        if sound_file:
            full_sound_path = resolve_asset(sound_file)
            if os.path.exists(full_sound_path):
                play_wav_crossplatform(full_sound_path)
            elif winsound:
                winsound.Beep(600, 100)

    except Exception:
        pass
# ==========================================
# СПРАВОЧНИК ПРАВИЛ D&D 5e И СТАРТОВЫЙ ПУЛ
# ==========================================
DND_RACES_RULES = {
    "Человек": {"bonus": {"Сила": 1, "Ловкость": 1, "Телосложение": 1, "Интеллект": 1, "Мудрость": 1, "Харизма": 1}, "trait": "Универсальность (+1 ко всем статам)"},
    "Эльф": {"bonus": {"Ловкость": 2, "Мудрость": 1}, "trait": "Острые чувства (+3 к атаке луком)"},
    "Зиморождённый Эльф": {"bonus": {"Ловкость": 2, "Телосложение": 1}, "trait": "Зоркость на снегу (+3 к точности луком)"},
    "Дворф": {"bonus": {"Телосложение": 2, "Сила": 2}, "trait": "Дварфийская устойчивость (+4 урона в ближнем бою)"},
    "Гном": {"bonus": {"Интеллект": 2, "Ловкость": 1}, "trait": "Гномья хитрость (+3 к магическим атакам)"},
    "Полуорк": {"bonus": {"Сила": 2, "Телосложение": 1}, "trait": "Свирепые атаки"},
    "Драконорождённый": {"bonus": {"Сила": 2, "Харизма": 1}, "trait": "Оружие дыхания (+4 стихийного урона)"},
    "Тифлинг": {"bonus": {"Харизма": 2, "Интеллект": 1}, "trait": "Адское наследие (+3 к магии)"},
    "Голиаф": {"bonus": {"Сила": 2, "Телосложение": 1}, "trait": "Выносливость камня (+4 физического урона)"},
    "Табакси": {"bonus": {"Ловкость": 2, "Харизма": 1}, "trait": "Кошачье проворство"},
    "Тритон": {"bonus": {"Сила": 1, "Телосложение": 1, "Харизма": 1}, "trait": "Зов глубин"},
    "Аасимар": {"bonus": {"Харизма": 2, "Мудрость": 1}, "trait": "Небесное сияние"},
    "Аракокра": {"bonus": {"Ловкость": 2, "Мудрость": 1}, "trait": "Полёт"},
    "Слизевик": {"bonus": {"Ловкость": 2, "Телосложение": 2}, "trait": "Аморфное тело"}
}

def get_mod(stat_val):
    return (stat_val - 10) // 2

def parse_hero_stats(hero):
    base = {"Сила": 10, "Ловкость": 10, "Телосложение": 10, "Интеллект": 10, "Мудрость": 10, "Харизма": 10}
    raw = hero.get("stats", "")
    if isinstance(raw, dict):
        base.update(raw)
    elif isinstance(raw, str):
        mapping = {"Сил": "Сила", "Лов": "Ловкость", "Тел": "Телосложение", "Инт": "Интеллект", "Муд": "Мудрость", "Хар": "Харизма"}
        for part in raw.split(","):
            if ":" in part:
                k, v = part.split(":", 1)
                full_k = mapping.get(k.strip(), k.strip())
                if full_k in base and v.strip().isdigit():
                    base[full_k] = int(v.strip())
    race_info = DND_RACES_RULES.get(hero.get("race", "Человек"), {"bonus": {}})
    for st_name, add_val in race_info["bonus"].items():
        base[st_name] += add_val
    return base

DEFAULT_HEROES_POOL = [
    {"epic_name": "Пользователь Разрушитель", "mana": 100, "first_name": "Пользователь", "last_name": "Гейм-Мастер", "school_class": "10Н1", "race": "Дворф", "age": 90, "quality": "Тактическое мышление", "gear": "Велосипед", "stats": "Сил: 15, Лов: 13, Тел: 14", "armor": "Тяжелая броня (AC 18)", "artifact": "Меч-ошибка (Космический Хаос)", "action": "Трава", "custom_img": "Стандартная"},
    ]

HEROES_POOL = [h.copy() for h in DEFAULT_HEROES_POOL]
# ==========================================
# ЧАСТЬ 3. ЛОГИКА БОЯ И АНИМАЦИЯ
# ==========================================
def animate_attack(action_type, russian_epic_name):
    global hero_id, fx_photos

    if russian_epic_name in saved_heroes_widgets:
        target_img_id = saved_heroes_widgets[russian_epic_name]["img_id"]
        target_txt_id = saved_heroes_widgets[russian_epic_name]["txt_id"]
        start_x = saved_heroes_widgets[russian_epic_name]["x"]
        start_y = saved_heroes_widgets[russian_epic_name]["y"]
        is_custom_token = True
    else:
        target_img_id = hero_id
        target_txt_id = "vlad_name_text"
        start_x = hero_x
        start_y = hero_y
        is_custom_token = False

        hero_img_path = None
        for h in HEROES_POOL:
            if h["epic_name"] == russian_epic_name:
                if h.get("custom_img", "Стандартная") != "Стандартная":
                    hero_img_path = resolve_asset(h["custom_img"])
                break
        if not hero_img_path:
            hero_img_path = resolve_asset(f"{russian_epic_name}.png")

        if HAS_PIL and hero_img_path and os.path.exists(hero_img_path):
            try:
                root.current_hero_photo = ImageTk.PhotoImage(Image.open(hero_img_path).resize((130, 130)))
                canvas.itemconfig(hero_id, image=root.current_hero_photo)
            except Exception:
                pass
        elif hasattr(root, 'vlad_blank'):
            canvas.itemconfig(hero_id, image=root.vlad_blank)

    stop_target_x = boss_x + 180
    stop_target_y = boss_y + 50
    steps = 15
    dx = (stop_target_x - start_x) / steps
    dy = (stop_target_y - start_y) / steps

    play_audio(action_type)
    sleep_time = 0.007 if action_type == "Велосипед" else 0.015

    for _ in range(steps):
        canvas.move(target_img_id, dx, dy)
        canvas.move(target_txt_id, dx, dy)
        root.update()
        time.sleep(sleep_time)

    fx_id = None
    if action_type in ["Магия", "Сила Магии", "Крит", "Палочка Хаоса"]:
        if HAS_PIL and os.path.exists(LIGHT_PATH):
            if "lightning" not in fx_photos:
                fx_photos["lightning"] = ImageTk.PhotoImage(Image.open(LIGHT_PATH).resize((150, 250)))
            fx_id = canvas.create_image(boss_x, boss_y - 50, image=fx_photos["lightning"])
        else:
            fx_id = canvas.create_text(boss_x, boss_y - 20, text="⚡", font=("Arial", 75), fill="#f1c40f")
    else:
        icons = {"Меч": ("⚔️", "#e74c3c"), "Попадание": ("⚔️", "#e74c3c"), "Лук": ("🏹", "#2ecc71"), "Посох": ("🔮", "#3498db"), "Велосипед": ("🚲", "#9b59b6")}
        em, col = icons.get(action_type, ("💥", "#ffffff"))
        fx_id = canvas.create_text(boss_x + 100, boss_y + 40, text=em, font=("Arial", 80, "bold"), fill=col)

    if action_type == "Крит": canvas.itemconfig(damage_text_id, text="КРИТИЧЕСКИЙ УДАР! -30 HP")
    elif action_type == "Велосипед": canvas.itemconfig(damage_text_id, text="РАЗГОН НА ВЕЛОСИПЕДЕ! -15 HP")
    elif action_type == "Палочка Хаоса": canvas.itemconfig(damage_text_id, text="ЭФФЕКТ ХАОСА ПАЛОЧКИ! -25 HP")
    else: canvas.itemconfig(damage_text_id, text=f"{action_type.upper()}! -12 HP")
    root.update()
    time.sleep(2.0)
    if fx_id:
        canvas.delete(fx_id)
    canvas.itemconfig(damage_text_id, text="")

    for _ in range(steps):
        canvas.move(target_img_id, -dx, -dy)
        canvas.move(target_txt_id, -dx, -dy)
        root.update()
        time.sleep(sleep_time)

    if not is_custom_token and hasattr(root, 'vlad_blank'):
        canvas.itemconfig(hero_id, image=root.vlad_blank)

def animate_boss_counter_attack():
    steps = 15
    boss_stop_x = hero_x - 170
    boss_stop_y = hero_y - 100
    dx = (boss_stop_x - boss_x) / steps
    dy = (boss_stop_y - boss_y) / steps
    for _ in range(steps):
        canvas.move(boss_id, dx, dy)
        root.update()
        time.sleep(0.015)
    fire_x, fire_y = boss_stop_x + 90, boss_stop_y + 40
    fire_bg_id = canvas.create_oval(fire_x - 45, fire_y - 45, fire_x + 45, fire_y + 45, fill="#e67e22", outline="#d35400", width=3)
    fire_id = canvas.create_text(fire_x, fire_y, text="🔥", font=("Arial", 90, "bold"), fill="#f1c40f")
    canvas.itemconfig(damage_text_id, text="ЛАГЕРЬ СЖЁГ БОСС! ПОРАЖЕНИЕ!", fill="#ff3333")
    root.update()
    time.sleep(2.0)
    canvas.delete(fire_bg_id)
    canvas.delete(fire_id)
    canvas.itemconfig(damage_text_id, text="")
    for _ in range(steps):
        canvas.move(boss_id, -dx, -dy)
        root.update()
        time.sleep(0.015)

class ClassicDndDialog:
    def __init__(self, parent, title, message, current_hero_name=""):
        self.result = None
        self.helped_by_ally = None
        self.helped_by_master = False

        self.top = tk.Toplevel(parent)
        self.top.title(title)
        self.top.geometry("540x480")
        self.top.resizable(False, False)
        self.top.attributes("-topmost", True)
        if hasattr(parent, "app_icon_photo"):
            try:
                self.top.iconphoto(False, parent.app_icon_photo)
            except Exception:
                pass
        x = (parent.winfo_screenwidth() // 2) - 270
        y = (parent.winfo_screenheight() // 2) - 240
        self.top.geometry(f"+{x}+{y}")

        lbl = tk.Label(self.top, text=message, font=("Arial", 10), justify="left", anchor="nw")
        lbl.pack(padx=20, pady=10, fill="both", expand=True)

        self.entry = tk.Entry(self.top, font=("Arial", 12, "bold"), width=20, justify="center")
        self.entry.pack(padx=20, pady=4)

        # БЛОК ВЗАИМОВЫРУЧКИ (ПОМОЩЬ ДРУГА ЦЕНОЙ СЛЕДУЮЩЕГО ХОДА И ПОМОЩЬ МАСТЕРА)
        if current_hero_name:
            help_box = tk.LabelFrame(self.top, text=" 🤝 Взаимовыручка (если игрок не справился сам) ", font=("Arial", 9, "bold"), fg="#27ae60")
            help_box.pack(padx=20, pady=6, fill="x")

            allies = [h["epic_name"] for h in HEROES_POOL if h["epic_name"] != current_hero_name and h["epic_name"] not in SKIP_NEXT_TURN]
            self.ally_var = tk.StringVar(value=allies[0] if allies else "Нет свободных")

            row_ally = tk.Frame(help_box)
            row_ally.pack(fill="x", padx=8, pady=3)
            tk.OptionMenu(row_ally, self.ally_var, *(allies if allies else ["Нет свободных"])).pack(side="left")

            self.btn_ally = tk.Button(row_ally, text="🤝 Помощь друга (пропуск след. хода)", font=("Arial", 9, "bold"), bg="#16a085", fg="white", command=self.trigger_ally_help)
            self.btn_ally.pack(side="right")
            if not allies:
                self.btn_ally.config(state="disabled")

            self.btn_master = tk.Button(help_box, text=f"👑 Помощь Мастера (Использовано: {MASTER_HELP_COUNT} — часто нельзя!)", font=("Arial", 9, "bold"), bg="#8e44ad", fg="white", command=self.trigger_master_help)
            self.btn_master.pack(fill="x", padx=8, pady=4)

        btn_frame = tk.Frame(self.top)
        btn_frame.pack(pady=10, fill="x", side="bottom")
        tk.Button(btn_frame, text="ОК", font=("Arial", 10, "bold"), width=12, command=self.on_ok, bg="#2ecc71", fg="white").pack(side="left", padx=65)
        tk.Button(btn_frame, text="Отмена", font=("Arial", 10), width=12, command=self.on_cancel).pack(side="right", padx=65)

        self.entry.focus_set()
        self.top.focus_force()
        self.top.grab_set()
        self.top.bind("<Return>", lambda e: self.on_ok())
        parent.wait_window(self.top)

    def trigger_ally_help(self):
        chosen = self.ally_var.get()
        if chosen and chosen != "Нет свободных":
            self.helped_by_ally = chosen
            if not self.entry.get().strip():
                self.entry.insert(0, "1")
            self.btn_ally.config(text=f"❤️ {chosen} жертвует след. ход!", bg="#27ae60", state="disabled")
            self.btn_master.config(state="disabled")

    def trigger_master_help(self):
        self.helped_by_master = True
        if not self.entry.get().strip():
            self.entry.insert(0, "1")
        self.btn_master.config(text="⚠️ ПОМОЩЬ МАСТЕРА АКТИВИРОВАНА!", bg="#d35400", state="disabled")
        self.btn_ally.config(state="disabled")

    def on_ok(self):
        self.result = self.entry.get().strip()
        self.top.destroy()

    def on_cancel(self):
        self.result = None
        self.top.destroy()
def run_battle_round():
    global MASTER_HELP_COUNT, SKIP_NEXT_TURN
    current_party = []
    kindness_helps_in_round = 0
    next_round_skips = set()

    for i, base_hero in enumerate(HEROES_POOL):
        hero = base_hero.copy()

        # Проверка пропуска хода после жертвы ради товарища
        if hero["epic_name"] in SKIP_NEXT_TURN:
            messagebox.showinfo(
                "Жертва ради союзника",
                f"🛡️ {hero['epic_name']} пропускает этот ход,\n"
                f"так как в прошлом раунде пожертвовал его ради помощи другу!"
            )
            SKIP_NEXT_TURN.remove(hero["epic_name"])
            continue

        mana_text = f"Запас Маны: {hero['mana']} ед." if hero['mana'] > 0 else "Без использования маны"
        prompt_msg = (f"Участник: {hero['epic_name']} ({hero['last_name']} {hero['first_name']})\n"
                      f"📊 Характеристики d20: {hero['stats']} | {mana_text}\n"
                      f"🛡️ Снаряжение: {hero['armor']} | Оружие: {hero['gear']}\n\n"
                      f"Введите цифру действия:\n"
                      f"1-МЕЧ ⚔️ | 2-ЛУК 🏹 | 3-ПОСОХ 🔮 | 4-ТРАВА 🌿 | 5-ВЕЛИК 🚲 | 6-МАГИЯ ✨\n"
                      f"Если участника НЕТ — оставьте пустым и жмите ENTER!")

        dialog = ClassicDndDialog(root, f"Обработка анкеты ({i+1}/{len(HEROES_POOL)})", prompt_msg, hero["epic_name"])
        if dialog.result is None:
            return

        if dialog.helped_by_ally:
            kindness_helps_in_round += 1
            next_round_skips.add(dialog.helped_by_ally)

        if dialog.helped_by_master:
            MASTER_HELP_COUNT += 1

        choice = dialog.result.strip()
        if choice == "":
            continue
        act_map = {"1": "Меч", "2": "Лук", "3": "Посох", "4": "Трава", "0": "Трава", "5": "Велосипед", "6": "Сила Магии"}
        if choice not in act_map:
            continue
        hero["action"] = act_map[choice]
        current_party.append(hero)

    SKIP_NEXT_TURN.update(next_round_skips)

    if not current_party:
        return

    active_fighters = sum(1 for h in current_party if h["action"] != "Трава")
    total_good_actions = active_fighters + kindness_helps_in_round
    BOSS_HP = max(15, active_fighters * 12)
    win_path = resolve_asset("win.wav")
    lose_path = resolve_asset("lose.wav")

    # Поражение, если Мастер помогал слишком часто (> 2 раз) или действий + взаимовыручки < 4
    if MASTER_HELP_COUNT > 2 or total_good_actions < 4:
        if os.path.exists(lose_path):
            play_wav_crossplatform(lose_path)
        elif winsound:
            winsound.Beep(146, 600)

        animate_boss_counter_attack()
        fail_msg = "💀 ПОРАЖЕНИЕ! МАСТЕР ПОМОГАЛ СЛИШКОМ ЧАСТО!" if MASTER_HELP_COUNT > 2 else "💀 ПОРАЖЕНИЕ! НЕ ХВАТИЛО ВЗАИМОПОМОЩИ!"
        canvas.itemconfig(damage_text_id, text=fail_msg, fill="#ff3333")
        return

    total_damage = 0
    for hero in current_party:
        act = hero["action"]
        if act == "Трава":
            continue
        full_stats = parse_hero_stats(hero)
        used_stat = {"Меч": "Сила", "Лук": "Ловкость", "Посох": "Мудрость", "Сила Магии": "Интеллект", "Велосипед": "Телосложение"}.get(act, "Сила")
        hit_roll = random.randint(1, 20) + get_mod(full_stats[used_stat]) + 2
        if act == "Сила Магии" and hero["gear"] == "Палочка Безумия":
            c_roll = random.randint(1, 4)
            if c_roll == 1: act = "Палочка Хаоса"
            elif c_roll == 2: hit_roll += 5
        if hero["race"] == "Зиморождённый Эльф" and act == "Лук":
            hit_roll += 3
        race_bonus = 4 if (hero["race"] == "Дворф" and act == "Меч") else 0
        if hit_roll >= 8 or act in ["Велосипед", "Палочка Хаоса"]:
            dmg = 15 if act == "Велосипед" else (25 if act == "Палочка Хаоса" else random.randint(6, 12) + race_bonus)
            total_damage += dmg
            animate_attack(act, hero["epic_name"])
        time.sleep(0.2)

    if total_damage < BOSS_HP and active_fighters >= 4:
        animate_attack("Крит", HEROES_POOL[0]["epic_name"])
    win_text = (f"🏆 ПОБЕДА ДОБРА! ВЗАИМОПОМОЩЬ СПАСЛА ОТРЯД ({kindness_helps_in_round} добрых дел)!"
                if kindness_helps_in_round > 0 else "🏆 ПОБЕДА! КОМАНДА САМА РАЗГРОМИЛА БОССА!")
    canvas.itemconfig(damage_text_id, text=win_text, fill="#2ecc71" if kindness_helps_in_round > 0 else "#f1c40f")
    root.update()
    if os.path.exists(win_path):
        play_wav_crossplatform(win_path)
    elif winsound:
        winsound.Beep(1046, 500)
def on_closing(event=None):
    if winsound:
        winsound.PlaySound(None, winsound.SND_PURGE)
    os._exit(0)
root.protocol("WM_DELETE_WINDOW", on_closing)
root.bind("<Escape>", on_closing)
root.bind("<Control-space>", lambda event: run_battle_round())
root.bind("<Control-Shift-B>", lambda event: run_battle_round())
# ========================================================
# ЧАСТЬ 4. ИЗОЛИРОВАННЫЕ ПРОФИЛИ КЛАССОВ И ИНТЕРФЕЙС
# ========================================================
DB_FILE_PATH = os.path.join(SAVE_DIR, "database.txt")
CONFIG_FILE_PATH = os.path.join(SAVE_DIR, "system_config.txt")
BOSS_NAME_CONFIG = os.path.join(SAVE_DIR, "boss_name_config.txt")
MASTER_NAME_CONFIG = os.path.join(SAVE_DIR, "master_name_config.txt")
HERO_NAMES_CONFIG = os.path.join(SAVE_DIR, "heroes_names_config.txt")
HERO_IMAGES_CONFIG = os.path.join(SAVE_DIR, "heroes_images_config.txt")

session_map_path = "Стандартная"
session_boss_path = "Стандартная"
current_boss_name_var = "Дракон Зеленоволосый"
current_active_copy_path = None
loaded_map_avatars = []
saved_heroes_widgets = {}

active_profile_label = canvas.create_text(screen_width // 2, 22, text="📁 Профиль: Общий (Создайте копию для класса)", font=("Arial", 10, "bold"), fill="#f1c40f")

def bring_all_characters_to_front():
    canvas.tag_lower("bg_layer")
    canvas.tag_raise(boss_id)
    canvas.tag_raise("boss_name_text")
    canvas.tag_raise(hero_id)
    canvas.tag_raise("vlad_name_text")
    canvas.tag_raise("hero_avatar_img")
    canvas.tag_raise("hero_name_text")
    canvas.tag_raise(damage_text_id)
    canvas.tag_raise(active_profile_label)

def apply_visual_state_on_canvas(map_p, boss_p, master_n, boss_n, heroes_list):
    global session_map_path, session_boss_path, current_boss_name_var, boss_id, hero_id
    session_map_path = map_p if map_p else "Стандартная"
    session_boss_path = boss_p if boss_p else "Стандартная"
    current_boss_name_var = boss_n if boss_n else "Дракон Зеленоволосый"

    resolved_map = resolve_asset(session_map_path) if session_map_path != "Стандартная" else MAP_PATH
    if HAS_PIL and resolved_map and os.path.exists(resolved_map):
        canvas.delete("bg_layer")
        root.bg_photo = ImageTk.PhotoImage(Image.open(resolved_map).resize((screen_width, screen_height)))
        canvas.create_image(0, 0, image=root.bg_photo, anchor="nw", tag="bg_layer")

    resolved_boss = resolve_asset(session_boss_path) if session_boss_path != "Стандартная" else BOSS_PATH
    if HAS_PIL and resolved_boss and os.path.exists(resolved_boss):
        root.boss_photo = ImageTk.PhotoImage(Image.open(resolved_boss).resize((220, 220)))
        if not canvas.find_withtag(boss_id):
            boss_id = canvas.create_image(boss_x, boss_y, image=root.boss_photo)
        else:
            canvas.itemconfig(boss_id, image=root.boss_photo)

    if heroes_list:
        m_img = heroes_list[0].get("custom_img", "Стандартная")
        resolved_master = resolve_asset(m_img) if m_img != "Стандартная" else resolve_asset("Влад Разрушитель.png")
        if HAS_PIL and resolved_master and os.path.exists(resolved_master):
            root.vlad_blank = ImageTk.PhotoImage(Image.open(resolved_master).resize((130, 130)))
            canvas.itemconfig(hero_id, image=root.vlad_blank)

    canvas.delete("vlad_name_text")
    canvas.create_text(hero_x, hero_y + 80, text=f"⚔️ {master_n} (Мастер)", font=("Arial", 11, "bold"), fill="white", tag="vlad_name_text")
    canvas.delete("boss_name_text")
    canvas.create_text(boss_x, boss_y + 130, text=f"🐉 {current_boss_name_var} (Босс)", font=("Arial", 12, "bold"), fill="#ff3333", tag="boss_name_text")

    canvas.delete("hero_avatar_img")
    canvas.delete("hero_name_text")
    saved_heroes_widgets.clear()
    loaded_map_avatars.clear()
    occupied_coords = [(hero_x, hero_y), (boss_x, boss_y)]

    for idx, h in enumerate(heroes_list):
        if idx == 0:
            continue
        h_name = h.get("epic_name", "Герой")
        h_img = h.get("custom_img", "Стандартная")
        valid_img = resolve_asset(h_img) if h_img != "Стандартная" else resolve_asset(f"{h_name}.png")
        if HAS_PIL and valid_img and os.path.exists(valid_img):
            try:
                pos_x, pos_y = hero_x + 160, hero_y
                for _ in range(100):
                    rx = random.randint(int(screen_width * 0.45), int(screen_width * 0.88))
                    ry = random.randint(int(screen_height * 0.25), int(screen_height * 0.82))
                    if not any(((rx - ox)**2 + (ry - oy)**2)**0.5 < 165 for ox, oy in occupied_coords):
                        pos_x, pos_y = rx, ry
                        break
                occupied_coords.append((pos_x, pos_y))
                photo_obj = ImageTk.PhotoImage(Image.open(valid_img).resize((130, 130)))
                loaded_map_avatars.append(photo_obj)
                img_id = canvas.create_image(pos_x, pos_y, image=photo_obj, tag="hero_avatar_img")
                txt_id = canvas.create_text(pos_x, pos_y + 80, text=f"⚔️ {h_name}", font=("Arial", 11, "bold"), fill="white", tag="hero_name_text")
                saved_heroes_widgets[h_name] = {"img_id": img_id, "txt_id": txt_id, "x": pos_x, "y": pos_y}
            except Exception:
                pass

    bring_all_characters_to_front()

def write_snapshot_to_json(target_json_path):
    snapshot = {
        "master_name": HEROES_POOL[0]["epic_name"] if HEROES_POOL else "Влад Разрушитель",
        "boss_name": current_boss_name_var,
        "map_path": session_map_path,
        "boss_path": session_boss_path,
        "heroes_pool": [h.copy() for h in HEROES_POOL]
    }
    with open(target_json_path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2)

def save_to_current_copy_only():
    global current_active_copy_path
    if current_active_copy_path and os.path.exists(current_active_copy_path):
        try:
            write_snapshot_to_json(current_active_copy_path)
            messagebox.showinfo("Сохранено в профиль", f"✅ Изменения записаны ТОЛЬКО в:\n{os.path.basename(current_active_copy_path)}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить:\n{e}")
    else:
        export_full_world_copy()

def export_full_world_copy():
    global current_active_copy_path
    file_path = filedialog.asksaveasfilename(
        title="Сохранить новую копию (Класс или Мероприятие)",
        initialdir=SAVE_DIR,
        initialfile="Класс_10Н1.json",
        defaultextension=".json",
        filetypes=[("Копия мира D&D (*.json)", "*.json")]
    )
    if not file_path:
        return
    try:
        write_snapshot_to_json(file_path)
        current_active_copy_path = file_path
        canvas.itemconfig(active_profile_label, text=f"📁 Активный профиль: {os.path.basename(file_path)}")
        messagebox.showinfo("Копия создана", f"📦 Создан отдельный файл:\n{os.path.basename(file_path)}\n\nВсе изменения теперь сохраняются только в него!")
    except Exception as e:
        messagebox.showerror("Ошибка", f"Не удалось сохранить копию:\n{e}")

def import_full_world_copy():
    global HEROES_POOL, current_active_copy_path
    file_path = filedialog.askopenfilename(
        title="Загрузить копию (Класс или Мероприятие)",
        initialdir=SAVE_DIR,
        filetypes=[("Копия мира D&D (*.json)", "*.json")]
    )
    if not file_path:
        return

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            snapshot = json.load(f)

        loaded_heroes = snapshot.get("heroes_pool") or snapshot.get("heroes") or []
        if loaded_heroes:
            HEROES_POOL.clear()
            HEROES_POOL.extend([h.copy() for h in loaded_heroes])

        m_name = snapshot.get("master_name") or (HEROES_POOL[0]["epic_name"] if HEROES_POOL else "Влад Разрушитель")
        b_name = snapshot.get("boss_name") or current_boss_name_var
        m_path = snapshot.get("map_path") or session_map_path
        b_path = snapshot.get("boss_path") or session_boss_path

        apply_visual_state_on_canvas(m_path, b_path, m_name, b_name, HEROES_POOL)
        current_active_copy_path = file_path
        canvas.itemconfig(active_profile_label, text=f"📁 Активный профиль: {os.path.basename(file_path)}")
        messagebox.showinfo("Профиль загружен", f"📂 Загружен файл: {os.path.basename(file_path)}\nКарта, Мастер, Босс и все герои ({len(HEROES_POOL)}) восстановлены!")
    except Exception as e:
        messagebox.showerror("Ошибка", f"Не удалось загрузить копию:\n{e}")

def reset_to_new_class():
    if not messagebox.askyesno("Новый класс", "Очистить отряд и сбросить карту/босса к стандартным для создания нового класса?"):
        return
    global HEROES_POOL, current_active_copy_path
    HEROES_POOL.clear()
    HEROES_POOL.extend([h.copy() for h in DEFAULT_HEROES_POOL])
    current_active_copy_path = None
    canvas.itemconfig(active_profile_label, text="📁 Профиль: Новый класс (Нажмите «Сохранить копию»)")
    apply_visual_state_on_canvas("Стандартная", "Стандартная", HEROES_POOL[0]["epic_name"], "Дракон Зеленоволосый", HEROES_POOL)
    messagebox.showinfo("Готово", "✨ Мир сброшен! Настройте новый класс и нажмите «📦 Сохранить как новую копию».")
custom_hero_data = {"Имя": "", "Раса": "Человек", "Класс": "Воин", "Броня": "Легкая (AC 12)", "Реликвия": "Глаз Векны (dnd.su)", "Картинка": "Стандартная"}
steps_list = ["Имя", "Раса", "Класс", "Броня", "Реликвия", "Картинка"]
current_step_idx = 0

label_title = canvas.create_text(140, 55, text="Создание героя (Шаг 1/6):", font=("Arial", 9, "bold"), fill="white")
label_field_name = canvas.create_text(140, 75, text="Введите Имя персонажа:", font=("Arial", 9, "italic"), fill="#9cdcfe")
entry_universal = tk.Entry(root, font=("Arial", 11), width=18, justify="center")
canvas.create_window(140, 105, window=entry_universal)

def choose_file_path():
    file_path = filedialog.askopenfilename(title="Выбрать аватар героя", filetypes=[("Изображения", "*.png *.jpg *.jpeg")])
    if file_path:
        custom_hero_data["Картинка"] = file_path
        entry_universal.delete(0, tk.END)
        entry_universal.insert(0, "Файл успешно выбран!")

def update_interface_step():
    current_field = steps_list[current_step_idx]
    canvas.itemconfig(label_title, text=f"Создание героя (Шаг {current_step_idx+1}/6):")
    canvas.itemconfig(label_field_name, text=f"Укажите {current_field}:")
    entry_universal.delete(0, tk.END)
    entry_universal.insert(0, custom_hero_data[current_field])

def go_next_step():
    global current_step_idx
    current_field = steps_list[current_step_idx]
    if current_field != "Картинка" or entry_universal.get().strip() != "Файл успешно выбран!":
        custom_hero_data[current_field] = entry_universal.get().strip()
    if current_step_idx < len(steps_list) - 1:
        current_step_idx += 1
        update_interface_step()
    else:
        h_name = custom_hero_data["Имя"] if custom_hero_data["Имя"] else "Новый Герой"
        HEROES_POOL.append({
            "epic_name": h_name, "mana": 50, "first_name": "Ученик", "last_name": "Гимназии",
            "school_class": "ОГ1 (5-11)", "race": custom_hero_data["Раса"], "dnd_class": custom_hero_data["Класс"], "age": 16,
            "quality": "Интерактивность", "gear": "Меч", "stats": "Сил: 14, Лов: 14, Тел: 14",
            "armor": custom_hero_data["Броня"], "artifact": custom_hero_data["Реликвия"], "action": "Трава", "custom_img": custom_hero_data["Картинка"]
        })
        current_step_idx = 0
        custom_hero_data["Имя"] = ""
        custom_hero_data["Картинка"] = "Стандартная"
        apply_visual_state_on_canvas(session_map_path, session_boss_path, HEROES_POOL[0]["epic_name"], current_boss_name_var, HEROES_POOL)
        update_interface_step()
        messagebox.showinfo("Герой добавлен", f"🛡️ Персонаж {h_name} добавлен! Нажмите «💾 Сохранить в текущий профиль».")

def go_prev_step():
    global current_step_idx
    if current_step_idx > 0:
        current_step_idx -= 1
        update_interface_step()

def delete_hero_forever():
    name_to_delete = entry_universal.get().strip()
    if not name_to_delete:
        messagebox.showwarning("Ошибка", "Введите имя персонажа в поле ввода!")
        return
    global HEROES_POOL
    HEROES_POOL = [h for h in HEROES_POOL if h["epic_name"] != name_to_delete]
    entry_universal.delete(0, tk.END)
    apply_visual_state_on_canvas(session_map_path, session_boss_path, HEROES_POOL[0]["epic_name"] if HEROES_POOL else "Мастер", current_boss_name_var, HEROES_POOL)

def rename_hero_on_map():
    old_name = entry_universal.get().strip()
    if not old_name:
        messagebox.showwarning("Ошибка", "Введите текущее имя героя или Мастера!")
        return
    dialog = ClassicDndDialog(root, "Переименование", f"Введите НОВОЕ имя для {old_name}:")
    if not dialog.result:
        return
    new_name = dialog.result.strip().replace("(Мастер)", "").strip()
    for h in HEROES_POOL:
        if h["epic_name"] == old_name:
            h["epic_name"] = new_name
            break
    entry_universal.delete(0, tk.END)
    apply_visual_state_on_canvas(session_map_path, session_boss_path, HEROES_POOL[0]["epic_name"], current_boss_name_var, HEROES_POOL)

def rename_boss_on_map():
    global current_boss_name_var
    dialog = ClassicDndDialog(root, "Имя Босса", "Введите новое имя для Босса:")
    if dialog.result:
        current_boss_name_var = dialog.result.strip().replace("(Босс)", "").strip()
        apply_visual_state_on_canvas(session_map_path, session_boss_path, HEROES_POOL[0]["epic_name"], current_boss_name_var, HEROES_POOL)

def change_hero_image_instantly():
    target_name = entry_universal.get().strip()
    if not target_name:
        messagebox.showwarning("Ошибка", "Введите имя героя или Мастера!")
        return
    file_path = filedialog.askopenfilename(title=f"Новый аватар для {target_name}", filetypes=[("Изображения", "*.png *.jpg *.jpeg")])
    if not file_path:
        return
    for h in HEROES_POOL:
        if h["epic_name"] == target_name:
            h["custom_img"] = file_path
            break
    entry_universal.delete(0, tk.END)
    apply_visual_state_on_canvas(session_map_path, session_boss_path, HEROES_POOL[0]["epic_name"], current_boss_name_var, HEROES_POOL)

def change_map_background_manual():
    global session_map_path
    file_path = filedialog.askopenfilename(title="Выбрать фон (Карту)", filetypes=[("Изображения", "*.png *.jpg *.jpeg")])
    if file_path and os.path.exists(file_path):
        session_map_path = file_path
        apply_visual_state_on_canvas(session_map_path, session_boss_path, HEROES_POOL[0]["epic_name"], current_boss_name_var, HEROES_POOL)

def change_boss_avatar_manual():
    global session_boss_path
    file_path = filedialog.askopenfilename(title="Выбрать изображение Босса", filetypes=[("Изображения", "*.png *.jpg *.jpeg")])
    if file_path and os.path.exists(file_path):
        session_boss_path = file_path
        apply_visual_state_on_canvas(session_map_path, session_boss_path, HEROES_POOL[0]["epic_name"], current_boss_name_var, HEROES_POOL)

settings_frame = tk.Frame(root, bg="#2c3e50", bd=3, relief="groove")

tk.Button(settings_frame, text="⚔️ НАЧАТЬ РАУНД БОЯ (d20)", font=("Arial", 10, "bold"), bg="#27ae60", fg="white", command=run_battle_round, width=22, relief="raised", bd=2).pack(pady=6, padx=10)
btn_frame = tk.Frame(settings_frame, bg="#2c3e50")
btn_frame.pack(pady=3, padx=10)
tk.Button(btn_frame, text="◀ Назад", font=("Arial", 9, "bold"), bg="#444444", fg="white", command=go_prev_step, width=8).pack(side="left", padx=2)
tk.Button(btn_frame, text="Вперёд ▶", font=("Arial", 9, "bold"), bg="#3498db", fg="white", command=go_next_step, width=8).pack(side="right", padx=2)

tk.Button(settings_frame, text="📂 Выбрать картинку героя", font=("Arial", 9, "bold"), bg="#f39c12", fg="white", command=choose_file_path, width=22).pack(pady=2)
tk.Button(settings_frame, text="🖼️ Изменить аватар героя", font=("Arial", 9, "bold"), bg="#2980b9", fg="white", command=change_hero_image_instantly, width=22).pack(pady=2)
tk.Button(settings_frame, text="📝 Переименовать героя", font=("Arial", 9, "bold"), bg="#2980b9", fg="white", command=rename_hero_on_map, width=22).pack(pady=2)
tk.Button(settings_frame, text="❌ Удалить героя по имени", font=("Arial", 9, "bold"), bg="#c0392b", fg="white", command=delete_hero_forever, width=22).pack(pady=2)
tk.Button(settings_frame, text="📝 Переименовать Босса", font=("Arial", 9, "bold"), bg="#2980b9", fg="white", command=rename_boss_on_map, width=22).pack(pady=2)
tk.Button(settings_frame, text="🗺️ Выбрать фон (Карту)", font=("Arial", 9, "bold"), bg="#34495e", fg="white", command=change_map_background_manual, width=22).pack(pady=2)
tk.Button(settings_frame, text="🐉 Выбрать Босса игры", font=("Arial", 9, "bold"), bg="#34495e", fg="white", command=change_boss_avatar_manual, width=22).pack(pady=2)

tk.Button(settings_frame, text="💾 Сохранить в текущий профиль", font=("Arial", 9, "bold"), bg="#2ecc71", fg="white", command=save_to_current_copy_only, width=22).pack(pady=4)
tk.Button(settings_frame, text="📦 Сохранить как новую копию", font=("Arial", 9, "bold"), bg="#16a085", fg="white", command=export_full_world_copy, width=22).pack(pady=2)
tk.Button(settings_frame, text="📂 Загрузить копию (Класс)", font=("Arial", 9, "bold"), bg="#2980b9", fg="white", command=import_full_world_copy, width=22).pack(pady=2)
tk.Button(settings_frame, text="✨ Новый класс (Сброс)", font=("Arial", 9, "bold"), bg="#8e44ad", fg="white", command=reset_to_new_class, width=22).pack(pady=2)

is_panel_visible = False
def toggle_engineering_panel():
    global is_panel_visible
    if not is_panel_visible:
        canvas.create_window(140, 360, window=settings_frame, tag="panel_window")
        is_panel_visible = True
    else:
        canvas.delete("panel_window")
        is_panel_visible = False

tk.Button(root, text="⚙️ ПАНЕЛЬ НАСТРОЕК СИСТЕМЫ", font=("Arial", 9, "bold"), bg="#2c3e50", fg="white", command=toggle_engineering_panel).place(x=35, y=8)
tk.Button(root, text="🏠 В ГЛАВНОЕ МЕНЮ", font=("Arial", 10, "bold"), bg="#c0392b", fg="white", command=on_closing).place(x=screen_width - 195, y=8)

apply_visual_state_on_canvas("Стандартная", "Стандартная", HEROES_POOL[0]["epic_name"], current_boss_name_var, HEROES_POOL)
update_interface_step()
root.mainloop()
