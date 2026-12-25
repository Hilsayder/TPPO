import random
import sqlite3
from datetime import date, timedelta
import pandas as pd
import streamlit as st


# ==============================================================================
# 1. БАЗА ДАННЫХ (SQLite 3, 3НФ, 1000 записей при инициализации)
# ==============================================================================
class HarvestDB:
    def __init__(self, db_path: str = "kruglov_harvest.db"):
        self.db_path = db_path
        self._init_schema()
        self._seed_if_empty()

    def _conn(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self):
        with self._conn() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS Поля (
                id_поля     INTEGER PRIMARY KEY AUTOINCREMENT,
                название    TEXT NOT NULL UNIQUE,
                площадь_га  REAL NOT NULL CHECK (площадь_га > 0),
                тип_почвы   TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS Культуры (
                id_культуры   INTEGER PRIMARY KEY AUTOINCREMENT,
                название      TEXT NOT NULL UNIQUE,
                ед_измерения  TEXT NOT NULL DEFAULT 'кг',
                ставка_руб    REAL NOT NULL CHECK (ставка_руб > 0)
            );

            CREATE TABLE IF NOT EXISTS Работники (
                id_работника  INTEGER PRIMARY KEY AUTOINCREMENT,
                таб_номер     INTEGER NOT NULL UNIQUE,
                фио           TEXT NOT NULL,
                должность     TEXT NOT NULL,
                телефон       TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS Журнал_сбора (
                id_записи      INTEGER PRIMARY KEY AUTOINCREMENT,
                дата_сбора     TEXT NOT NULL,
                id_поля        INTEGER NOT NULL,
                id_культуры    INTEGER NOT NULL,
                id_работника   INTEGER NOT NULL,
                масса_кг       REAL NOT NULL CHECK (масса_кг > 0),
                начислено_руб  REAL NOT NULL CHECK (начислено_руб > 0),
                FOREIGN KEY (id_поля) REFERENCES Поля(id_поля) ON DELETE RESTRICT,
                FOREIGN KEY (id_культуры) REFERENCES Культуры(id_культуры) ON DELETE RESTRICT,
                FOREIGN KEY (id_работника) REFERENCES Работники(id_работника) ON DELETE RESTRICT
            );
            """)

    def _seed_if_empty(self):
        with self._conn() as c:
            if c.execute("SELECT COUNT(*) FROM Поля").fetchone()[0] == 0:
                c.executemany(
                    "INSERT INTO Поля (название, площадь_га, тип_почвы) VALUES (?, ?, ?)",
                    [
                        ("Поле №1 «Северное»", 45.5, "Чернозём"),
                        ("Поле №2 «Южное»", 38.0, "Чернозём"),
                        ("Поле №3 «Пойма»", 22.3, "Суглинок"),
                        ("Поле №4 «Дальнее»", 60.0, "Чернозём"),
                        ("Поле №5 «Заречное»", 18.7, "Супесь"),
                    ],
                )

            if c.execute("SELECT COUNT(*) FROM Культуры").fetchone()[0] == 0:
                c.executemany(
                    "INSERT INTO Культуры (название, ед_измерения, ставка_руб) VALUES (?, ?, ?)",
                    [
                        ("Пшеница озимая", "кг", 2.50),
                        ("Кукуруза", "кг", 2.20),
                        ("Подсолнечник", "кг", 4.10),
                        ("Картофель", "кг", 3.80),
                        ("Яблоки", "кг", 6.50),
                    ],
                )

            if c.execute("SELECT COUNT(*) FROM Работники").fetchone()[0] == 0:
                c.executemany(
                    "INSERT INTO Работники (таб_номер, фио, должность, телефон) VALUES (?, ?, ?, ?)",
                    [
                        (101, "Иванов Сергей Петрович", "Комбайнёр", "+7-918-111-01-01"),
                        (102, "Петрова Анна Николаевна", "Сборщик урожая", "+7-918-111-01-02"),
                        (103, "Сидоров Дмитрий Олегович", "Тракторист", "+7-918-111-01-03"),
                        (104, "Козлова Мария Ивановна", "Сборщик урожая", "+7-918-111-01-04"),
                        (105, "Морозов Алексей Викторович", "Бригадир / Учётчик", "+7-918-111-01-05"),
                        (106, "Новикова Елена Сергеевна", "Сборщик урожая", "+7-918-111-01-06"),
                        (107, "Волков Игорь Андреевич", "Механизатор", "+7-918-111-01-07"),
                        (108, "Соколов Артём Денисович", "Сборщик урожая", "+7-918-111-01-08"),
                        (109, "Лебедева Ольга Павловна", "Сборщик урожая", "+7-918-111-01-09"),
                        (110, "Фёдоров Максим Юрьевич", "Водитель-экспедитор", "+7-918-111-01-10"),
                    ],
                )

            # Генерируем ровно 1000 записей в Журнал_сбора, если таблица пустая
            if c.execute("SELECT COUNT(*) FROM Журнал_сбора").fetchone()[0] == 0:
                rng = random.Random(42)
                field_ids = [r[0] for r in c.execute("SELECT id_поля FROM Поля").fetchall()]
                crop_rows = c.execute("SELECT id_культуры, ставка_руб FROM Культуры").fetchall()
                worker_ids = [r[0] for r in c.execute("SELECT id_работника FROM Работники").fetchall()]

                start_dt = date(2026, 6, 1)
                batch = []
                for _ in range(1000):
                    dt = (start_dt + timedelta(days=rng.randint(0, 150))).isoformat()
                    f_id = rng.choice(field_ids)
                    c_id, rate = rng.choice(crop_rows)
                    w_id = rng.choice(worker_ids)
                    mass = round(rng.uniform(40.0, 950.0), 1)
                    pay = round(mass * rate, 2)
                    batch.append((dt, f_id, c_id, w_id, mass, pay))

                c.executemany(
                    """
                    INSERT INTO Журнал_сбора (дата_сбора, id_поля, id_культуры, id_работника, масса_кг, начислено_руб)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    batch,
                )

    # --- Чтение справочников ---
    def get_fields(self) -> pd.DataFrame:
        with self._conn() as c:
            return pd.read_sql_query("SELECT * FROM Поля ORDER BY id_поля", c)

    def get_crops(self) -> pd.DataFrame:
        with self._conn() as c:
            return pd.read_sql_query("SELECT * FROM Культуры ORDER BY id_культуры", c)

    def get_workers(self) -> pd.DataFrame:
        with self._conn() as c:
            return pd.read_sql_query("SELECT * FROM Работники ORDER BY таб_номер", c)

    # --- Добавление в справочники ---
    def add_worker(self, tab_num: int, fio: str, role: str, phone: str):
        with self._conn() as c:
            c.execute(
                "INSERT INTO Работники (таб_номер, фио, должность, телефон) VALUES (?, ?, ?, ?)",
                (tab_num, fio.strip(), role.strip(), phone.strip()),
            )

    def add_field(self, name: str, area: float, soil: str):
        with self._conn() as c:
            c.execute(
                "INSERT INTO Поля (название, площадь_га, тип_почвы) VALUES (?, ?, ?)",
                (name.strip(), area, soil.strip()),
            )

    def add_crop(self, name: str, unit: str, rate: float):
        with self._conn() as c:
            c.execute(
                "INSERT INTO Культуры (название, ед_измерения, ставка_руб) VALUES (?, ?, ?)",
                (name.strip(), unit.strip(), rate),
            )

    # --- Добавление записи сбора урожая ---
    def add_harvest(self, dt: str, field_id: int, crop_id: int, worker_id: int, mass: float):
        with self._conn() as c:
            rate = c.execute(
                "SELECT ставка_руб FROM Культуры WHERE id_культуры = ?", (crop_id,)
            ).fetchone()[0]
            pay = round(mass * rate, 2)
            c.execute(
                """
                INSERT INTO Журнал_сбора (дата_сбора, id_поля, id_культуры, id_работника, масса_кг, начислено_руб)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (dt, field_id, crop_id, worker_id, mass, pay),
            )
            return pay

    # --- Журнал и отчёты ---
    def get_journal(self, limit: int = 200) -> pd.DataFrame:
        with self._conn() as c:
            return pd.read_sql_query(
                f"""
                SELECT j.id_записи AS ID,
                       j.дата_сбора AS Дата,
                       p.название AS Поле,
                       k.название AS Культура,
                       r.фио AS Работник,
                       j.масса_кг AS "Масса (кг)",
                       j.начислено_руб AS "Начислено (руб.)"
                FROM Журнал_сбора j
                JOIN Поля p ON j.id_поля = p.id_поля
                JOIN Культуры k ON j.id_культуры = k.id_культуры
                JOIN Работники r ON j.id_работника = r.id_работника
                ORDER BY j.id_записи DESC
                LIMIT {limit}
                """,
                c,
            )

    def get_summary_count(self) -> tuple[int, float, float]:
        with self._conn() as c:
            row = c.execute(
                "SELECT COUNT(*), COALESCE(SUM(масса_кг), 0), COALESCE(SUM(начислено_руб), 0) FROM Журнал_сбора"
            ).fetchone()
            return int(row[0]), float(row[1]), float(row[2])

    def get_report_by_field_crop(self) -> pd.DataFrame:
        with self._conn() as c:
            return pd.read_sql_query(
                """
                SELECT p.название AS Поле,
                       k.название AS Культура,
                       COUNT(j.id_записи) AS "Кол-во записей",
                       ROUND(SUM(j.масса_кг), 1) AS "Собрано всего (кг)",
                       ROUND(SUM(j.масса_кг) / 100.0, 2) AS "В центнерах (ц)"
                FROM Журнал_сбора j
                JOIN Поля p ON j.id_поля = p.id_поля
                JOIN Культуры k ON j.id_культуры = k.id_культуры
                GROUP BY p.id_поля, k.id_культуры
                ORDER BY "Собрано всего (кг)" DESC
                """,
                c,
            )

    def get_report_by_workers(self) -> pd.DataFrame:
        with self._conn() as c:
            return pd.read_sql_query(
                """
                SELECT r.таб_номер AS "Таб. №",
                       r.фио AS Работник,
                       r.должность AS Должность,
                       COUNT(j.id_записи) AS "Смен / записей",
                       ROUND(SUM(j.масса_кг), 1) AS "Выработка (кг)",
                       ROUND(SUM(j.начислено_руб), 2) AS "К выплате (руб.)"
                FROM Журнал_сбора j
                JOIN Работники r ON j.id_работника = r.id_работника
                GROUP BY r.id_работника
                ORDER BY "К выплате (руб.)" DESC
                """,
                c,
            )


# ==============================================================================
# 2. ВЕБ-ИНТЕРФЕЙС STREAMLIT (ООО «Круглов» — Тёмная агро-тема)
# ==============================================================================
st.set_page_config(
    page_title="ООО «Круглов» — Учёт сбора урожая",
    page_icon="🌾",
    layout="wide",
)

st.markdown(
    """
    <style>
        .stApp { background-color: #0F1710; color: #F0FDF4; }
        section[data-testid="stSidebar"] { background-color: #142117; border-right: 1px solid #224129; }
        .agro-banner {
            background: linear-gradient(135deg, #1A3A22 0%, #0F1710 100%);
            border: 1px solid #4ADE80;
            border-radius: 12px;
            padding: 18px 24px;
            margin-bottom: 20px;
        }
        div[data-testid="stMetric"] {
            background-color: #18291B;
            border: 1px solid #2D4F35;
            border-left: 4px solid #EAB308;
            padding: 12px 16px;
            border-radius: 10px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def load_db():
    return HarvestDB("kruglov_harvest.db")


db = load_db()

total_rows, total_kg, total_rub = db.get_summary_count()

with st.sidebar:
    st.markdown("## 🌾 ООО «Круглов»")
    st.caption("ИС учёта сбора урожая")
    st.divider()
    section = st.radio(
        "Навигация",
        [
            "📝 Журнал сбора урожая",
            "👥 Справочники (добавление)",
            "📊 Отчёты (2 формы)",
        ],
    )
    st.divider()
    st.metric("Записей в базе SQLite", f"{total_rows:,}".replace(",", " "))

st.markdown(
    """
    <div class="agro-banner">
        <h2 style="margin:0; color:#DCFCE7;">🌾 ООО «Круглов» — Учёт сбора урожая</h2>
        <p style="margin:6px 0 0 0; color:#BBF7D0; font-size:14px;">
            База данных SQLite 3 (3НФ) • Ведение работников, полей и культур • Автоматический расчёт оплаты
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------- РАЗДЕЛ 1: ЖУРНАЛ СБОРА ----------------
if section == "📝 Журнал сбора урожая":
    m1, m2, m3 = st.columns(3)
    m1.metric("Всего записей в БД", f"{total_rows:,}".replace(",", " "))
    m2.metric("Собрано урожая", f"{total_kg / 1000:,.2f} т".replace(",", " "))
    m3.metric("Начислено оплаты", f"{total_rub:,.2f} ₽".replace(",", " "))

    st.subheader("Добавить запись о сборе урожая")
    df_f = db.get_fields()
    df_c = db.get_crops()
    df_w = db.get_workers()

    field_map = {row["название"]: int(row["id_поля"]) for _, row in df_f.iterrows()}
    crop_map = {f"{row['название']} ({row['ставка_руб']} ₽/кг)": int(row["id_культуры"]) for _, row in df_c.iterrows()}
    worker_map = {f"[{row['таб_номер']}] {row['фио']}": int(row["id_работника"]) for _, row in df_w.iterrows()}

    with st.form("add_harvest_form", clear_on_submit=True):
        c1, c2, c3, c4, c5 = st.columns([1.1, 1.3, 1.4, 1.6, 1.0])
        in_date = c1.date_input("Дата сбора", value=date(2026, 10, 15))
        in_field = c2.selectbox("Поле", list(field_map.keys()))
        in_crop = c3.selectbox("Культура", list(crop_map.keys()))
        in_worker = c4.selectbox("Работник", list(worker_map.keys()))
        in_mass = c5.number_input("Масса (кг)", min_value=1.0, value=250.0, step=10.0)
        submitted = st.form_submit_button("➕ Записать в журнал", type="primary", use_container_width=True)
        if submitted:
            pay = db.add_harvest(
                in_date.isoformat(),
                field_map[in_field],
                crop_map[in_crop],
                worker_map[in_worker],
                in_mass,
            )
            st.success(f"Запись добавлена в БД! Начислено работнику: {pay:.2f} ₽")
            st.rerun()

    st.subheader("Последние записи журнала (показаны 200 из 1000+)")
    st.dataframe(db.get_journal(limit=200), use_container_width=True, hide_index=True, height=380)

# ---------------- РАЗДЕЛ 2: СПРАВОЧНИКИ + ДОБАВЛЕНИЕ ЛЮДЕЙ ----------------
elif section == "👥 Справочники (добавление)":
    t_workers, t_fields, t_crops = st.tabs(["👷 Работники", "🗺️ Поля", "🌽 Культуры"])

    with t_workers:
        st.subheader("Добавить нового работника")
        with st.form("add_worker_form", clear_on_submit=True):
            wc1, wc2, wc3, wc4 = st.columns([1.0, 2.2, 1.5, 1.5])
            w_tab = wc1.number_input("Таб. номер", min_value=1, value=int(db.get_workers()["таб_номер"].max()) + 1, step=1)
            w_fio = wc2.text_input("ФИО работника", placeholder="Например: Смирнов Павел Иванович")
            w_role = wc3.selectbox("Должность", ["Сборщик урожая", "Комбайнёр", "Тракторист", "Механизатор", "Водитель-экспедитор", "Бригадир / Учётчик"])
            w_phone = wc4.text_input("Телефон", placeholder="+7-918-000-00-00")
            if st.form_submit_button("➕ Добавить работника", type="primary"):
                if not w_fio.strip():
                    st.error("Укажите ФИО работника.")
                else:
                    try:
                        db.add_worker(int(w_tab), w_fio, w_role, w_phone)
                        st.success(f"Работник «{w_fio}» успешно добавлен в базу!")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Работник с таким табельным номером уже существует.")
        st.dataframe(db.get_workers(), use_container_width=True, hide_index=True)

    with t_fields:
        st.subheader("Добавить новое поле")
        with st.form("add_field_form", clear_on_submit=True):
            fc1, fc2, fc3 = st.columns([2.0, 1.2, 1.5])
            f_name = fc1.text_input("Название поля", placeholder="Поле №6 «Восточное»")
            f_area = fc2.number_input("Площадь (га)", min_value=0.1, value=25.0, step=0.5)
            f_soil = fc3.selectbox("Тип почвы", ["Чернозём", "Суглинок", "Супесь", "Песчаная"])
            if st.form_submit_button("➕ Добавить поле", type="primary"):
                if not f_name.strip():
                    st.error("Укажите название поля.")
                else:
                    try:
                        db.add_field(f_name, float(f_area), f_soil)
                        st.success(f"Поле «{f_name}» добавлено!")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Поле с таким названием уже есть.")
        st.dataframe(db.get_fields(), use_container_width=True, hide_index=True)

    with t_crops:
        st.subheader("Добавить новую культуру")
        with st.form("add_crop_form", clear_on_submit=True):
            cc1, cc2, cc3 = st.columns([2.0, 1.0, 1.2])
            c_name = cc1.text_input("Название культуры", placeholder="Свёкла сахарная")
            c_unit = cc2.text_input("Ед. изм.", value="кг")
            c_rate = cc3.number_input("Ставка оплаты (₽/кг)", min_value=0.1, value=3.0, step=0.1)
            if st.form_submit_button("➕ Добавить культуру", type="primary"):
                if not c_name.strip():
                    st.error("Укажите название культуры.")
                else:
                    try:
                        db.add_crop(c_name, c_unit, float(c_rate))
                        st.success(f"Культура «{c_name}» добавлена!")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Такая культура уже есть в справочнике.")
        st.dataframe(db.get_crops(), use_container_width=True, hide_index=True)

# ---------------- РАЗДЕЛ 3: 2 ОТЧЁТА БЕЗ ДУБЛИРОВАНИЯ ----------------
elif section == "📊 Отчёты (2 формы)":
    tab_r1, tab_r2 = st.tabs([
        "1. Сводный отчёт по сбору урожая (поля и культуры)",
        "2. Реестр выработки сотрудников (оплата труда)",
    ])

    with tab_r1:
        df_rep1 = db.get_report_by_field_crop()
        st.dataframe(df_rep1, use_container_width=True, hide_index=True)
        st.download_button(
            "📥 Скачать сводный отчёт (CSV)",
            df_rep1.to_csv(index=False).encode("utf-8-sig"),
            file_name="svodny_otchet_urozhay.csv",
            mime="text/csv",
        )

    with tab_r2:
        df_rep2 = db.get_report_by_workers()
        col_t, col_ch = st.columns([1.4, 1.0])
        with col_t:
            st.dataframe(df_rep2, use_container_width=True, hide_index=True)
            st.download_button(
                "📥 Скачать реестр выработки (CSV)",
                df_rep2.to_csv(index=False).encode("utf-8-sig"),
                file_name="reestr_vyrabotki_kruglov.csv",
                mime="text/csv",
            )
        with col_ch:
            st.bar_chart(df_rep2.set_index("Работник")[["К выплате (руб.)"]], color="#4ADE80")
