import duckdb
con = duckdb.connect('data/crop_data.duckdb', read_only=True)
print("COLUMNS:")
print(con.sql('DESCRIBE crop_rules'))
print("\nDATA:")
print(con.sql('SELECT * FROM crop_rules'))
con.close()
