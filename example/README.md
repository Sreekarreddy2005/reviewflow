# Example invoice calculator

Run with Python 3.12. Input is a nonnegative integer in paise. Output includes 18% tax rounded to the nearest paise.

    echo 10000 | python main.py
    python -m unittest discover -s tests

For net 10000 the output should be 11800. For net 0 it should be 0.
