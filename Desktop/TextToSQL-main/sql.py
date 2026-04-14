from database import DB_PATH, get_database_overview, initialize_database


if __name__ == "__main__":
    initialize_database()
    print(f"Database ready: {DB_PATH.name}")
    for item in get_database_overview():
        print(f"{item['table']}: {item['rows']} rows")
