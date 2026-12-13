# Pylint-raportti

Pylint antaa seuraavan raportin sovelluksesta:

```
************* Module app
app.py:108:0: R0914: Too many local variables (18/15) (too-many-locals)
app.py:219:0: R0911: Too many return statements (7/6) (too-many-return-statements)
app.py:271:0: R0911: Too many return statements (7/6) (too-many-return-statements)
app.py:401:0: R0911: Too many return statements (7/6) (too-many-return-statements)
app.py:639:0: R0911: Too many return statements (7/6) (too-many-return-statements)
************* Module config
config.py:3:0: C0304: Final newline missing (missing-final-newline)
config.py:3:0: C0103: Constant name "secret_key" doesn't conform to UPPER_CASE naming style (invalid-name)
************* Module songs
songs.py:196:0: R0913: Too many arguments (6/5) (too-many-arguments)
songs.py:196:0: R0917: Too many positional arguments (6/5) (too-many-positional-arguments)

------------------------------------------------------------------
Your code has been rated at 9.85/10 (previous run: 9.85/10, -0.00)
```
