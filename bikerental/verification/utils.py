import random

# Verhoeff algorithm tables
d = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 0, 9, 8, 2, 1, 5, 4, 3],
    [8, 7, 1, 0, 9, 3, 2, 6, 5, 4],
    [9, 8, 2, 1, 0, 4, 3, 7, 6, 5]
]

p = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]
]

# inverse table needed when generating check digit
inv = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def validate_aadhaar_verhoeff(aadhaar):
    """
    Validate Aadhaar-like 12-digit number using Verhoeff algorithm.
    Returns True if valid, False otherwise.
    """
    if not aadhaar or len(aadhaar) != 12 or not aadhaar.isdigit():
        return False
    c = 0
    # process right-to-left
    for i in range(12):
        c = d[c][p[i % 8][int(aadhaar[11 - i])]]
    return c == 0


def generate_check_digit(num_str):
    """
    Given a numeric string (e.g., first 11 digits), return the Verhoeff check digit as a string.
    """
    c = 0
    for i, ch in enumerate(reversed(num_str)):
        c = d[c][p[(i + 1) % 8][int(ch)]]
    return str(inv[c])


def generate_test_aadhaar(n=5):
    """
    Generate n synthetic 12-digit Aadhaar-like numbers (safe for testing).
    Each is 11 random digits + computed Verhoeff check digit.
    """
    results = []
    for _ in range(n):
        first11 = ''.join(str(random.randint(0, 9)) for _ in range(11))
        check = generate_check_digit(first11)
        candidate = first11 + check
        results.append(candidate)
    return results


def generate_otp():
    """
    Generate a 6-digit OTP for demo purposes.
    """
    return str(random.randint(100000, 999999))
