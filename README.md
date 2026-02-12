# Mini-Shop: Система управления заказами

Реализация сервиса для работы с заказами в интернет-магазине, включая гибкую модель категорий, управление остатками и REST API для модификации заказов.

## Техническое задание

**1. Спроектировать схему БД**  
   Модель данных — реляционная.  
   Сущности:  
   - Номенклатура: наименование, количество, цена.  
   - Каталог номенклатуры / Дерево категорий:  
     Категории могут иметь неограниченный уровень вложенности. Схема должна поддерживать добавление категорий любого уровня без модификации структуры.  
     Пример дерева:
     ```
      Бытовая техника
        ├── Стиральные машины
        ├── Холодильники
        │   ├── однокамерные
        │   └── двухкамерные
        ├── Телевизоры
        │   └── ...
        ├── ...
        │
      Компьютеры
        ├── Ноутбуки
        │   ├── 17"
        │   └── 19"
        │   └── ...
        └── Моноблоки
            └── ...
     ```
   - Клиенты: ФИО, контактные данные, адрес.  
   - Заказы покупателей: возможность формирования заказа из произвольного набора товаров.

**2. Написать SQL-запросы:**  
   2.1. Получение суммы товаров, заказанных каждым клиентом (ФИО клиента, сумма).  
   2.2. Подсчёт количества дочерних элементов первого уровня вложенности для каждой категории.  
   2.3.1. Создание представления «Топ-5 самых покупаемых товаров за последний месяц» (наименование товара, категория 1-го уровня, общее количество проданных штук).  
   2.3.2. Анализ запроса и предложения по оптимизации производительности при высокой нагрузке.

**3. Реализовать REST-сервис «Добавление товара в заказ»**  
   Метод принимает ID заказа, ID товара и количество.  
   - Если товар уже есть в заказе — увеличивается его количество.  
   - Если товар отсутствует на складе — возвращается ошибка.  
   - Технологический стек: Python, FastAPI, SQLAlchemy, PostgreSQL.  
   Обязательна контейнеризация и документация.

---

## Реализация

### 1. Даталогическая схема БД

Схема спроектирована с использованием паттерна `Closure Table` для эффективной работы с древовидной структурой категорий.

![Даталогическая схема БД](db_schema_crow.png)

### 2. SQL-запросы

#### 2.1. Сумма заказов по клиентам
```sql
SELECT c.id, c.name, c.family_name, SUM(o.total_price) AS total
FROM orders o LEFT JOIN customers c 
     ON c.id = o.customer_id
GROUP BY c.id
ORDER BY total DESC;
```

#### 2.2. Количество дочерних категорий первого уровня
```sql
SELECT c.id, c.name, COUNT(*) AS subcats_lvl1
FROM categories c 
LEFT JOIN categories_closure tree
    ON c.id = tree.descendant_id
	AND tree.depth = 1
JOIN categories_closure cc
    ON c.id = cc.ancestor_id
	AND cc.depth = 1
WHERE tree.ancestor_id IS NULL
GROUP BY c.id, c.name;
```

#### 2.3.1. Топ-5 самых покупаемых товаров за последний месяц
```sql
DROP VIEW IF EXISTS Top5_Products_Last_Month;

CREATE OR REPLACE VIEW Top5_Products_Last_Month AS
SELECT o.id AS order_id, p.name AS prod_name,
      cat.id AS cat_id, cat.name AS cat_name,
      cc.ancestor_id, cc.descendant_id, cc.depth, 
      parent_cat.ancestor_id AS par_cat_anc_id, 
      parent_cat.descendant_id AS par_cat_desc_id, 
      c.name AS prod_cat, oi.quantity, o.created_at
FROM orders o 
JOIN order_items oi ON o.id = oi.order_id
JOIN products p ON oi.product_id = p.id
JOIN categories cat ON cat.id = p.category_id
JOIN categories_closure cc ON cat.id = cc.descendant_id
	AND cc.depth = (SELECT MAX(depth - 1)
					FROM categories_closure cc2
					WHERE cc2.descendant_id = cat.id)
JOIN categories_closure parent_cat ON cc.ancestor_id = parent_cat.ancestor_id
	AND parent_cat.depth = 0
JOIN categories c ON c.id = parent_cat.descendant_id
WHERE o.status <> 'canceled'
    AND o.created_at > NOW() - INTERVAL '1 month';

SELECT prod_name, prod_cat, COUNT(quantity) AS total
FROM Top5_Products_Last_Month
GROUP BY prod_cat, prod_name
ORDER BY total DESC, prod_name
LIMIT 5;
```

#### 2.3.2. Оптимизация
Возможные пути:
- Переделать часть с коррелированным запросом (т.к. на больших таблицах будет тормозить), например, добавив в модель «Category» дополнительные поля «tree_level», «descendant_of_subcat», чтобы не вычислять каждый раз нужный уровень, а брать напрямую.
- Заранее агрегировать данные, и периодически обновлять во время, когда по статистике наименьшая нагрузка на сайт.
- Добавить индексы на часто требуемые поля, например, подкатегории уровня 1, или статус заказа.


### 3. REST API сервис

#### Возможности сервиса
- Добавление товара в существующий заказ.
- Увеличение/уменьшение количества позиции.
- Полное удаление позиции из заказа (передача отрицательного количества, большее или равное текущему).
- Автоматический пересчёт общей стоимости заказа.
- Валидация наличия товара на складе.

#### Технологический стек
- Backend: Python 3.13, FastAPI 0.128
- ORM: SQLAlchemy 2.0+ (асинхронный режим)
- База данных: PostgreSQL 17
- Контейнеризация: Docker, Docker Compose
- Документация: Swagger UI (OpenAPI)

#### Структура проекта
```
mini-shop/
   ├── .env                     # Переменные окружения
   ├── .gitignore               # Исключённые файлы
   ├── .dockerignore            # Файлы, исключаемые при сборке Docker-образа
   ├── docker-compose.yml       # Оркестрация сервисов: PostgreSQL, pgAdmin, FastAPI
   ├── Dockerfile               # Описание сборки образа приложения (Python + uvicorn)
   ├── entrypoint.sh            # Скрипт запуска: ожидание БД → загрузка мок-данных → запуск сервера
   ├── requirements.txt         # Зависимости Python
   ├── main.py                  # Точка входа: инициализация FastAPI и подключение роутеров
   ├── README.md                # Документация проекта
   │
   ├── api/
   │   └── order_service.py     # Эндпоинты REST API: /orders/{id}/items
   │
   ├── config/
   │   └── config.py            # Загрузка конфигурации из .env
   │
   ├── db/
   │   ├── __init__.py          
   │   ├── database.py          # Создание engine и AsyncSession
   │   └── models.py            # ORM-модели
   │
   ├── mock-data/               # Тестовые данные
   │   ├── categories.csv
   │   ├── categories_closure.csv
   │   ├── customers.csv
   │   ├── order_items.csv
   │   ├── orders.csv
   │   ├── products.csv
   │   └── refresh_orders.ipynb  # Jupyter Notebook для обновления дат
   │
   │
   └── utils/
      ├── __init__.py         
      └── csv_loader.py       # Синхронная загрузка мок-данных из CSV
```

#### Запуск проекта

1. Клонировать репозиторий:
   ```bash
   git clone https://github.com/Sergei-MIKHAYLOV/mini-shop.git
   cd mini-shop
   ```

2. Собрать и запустить сервисы:
   ```bash
   docker-compose up --build
   ```

3. Доступные интерфейсы:
   - API Documentation: http://localhost:8000/docs
   - pgAdmin (управление БД): http://localhost:5050

#### Настройка pgAdmin

Для подключения к базе данных выполнить следующие действия:
1. Войти в pgAdmin, используя учётные данные:  
   - e-mail: `admin@example.com`  
   - Пароль: `1111`
2. Нажать Add New Server.
3. Во вкладке General указать имя сервера: `mini-shop-db`.
4. Во вкладке Connection задать параметры подключения:  
     - Host: `postgresDB`  
     - Port: `5432`  
     - Maintenance database: `mini_shop`  
     - Username: `app_user`  
     - Password: `1111`
5. Нажать Save.