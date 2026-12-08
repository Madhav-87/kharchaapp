"""Formatting helpers for human-readable notification amounts."""


def format_paise_as_rupees(amount_paise):
    """Format integer paise as an INR amount without changing its stored unit."""
    rupees, paise = divmod(int(amount_paise), 100)
    digits = str(rupees)
    if len(digits) > 3:
        last_group = digits[-3:]
        leading = digits[:-3]
        groups = []
        while len(leading) > 2:
            groups.insert(0, leading[-2:])
            leading = leading[:-2]
        groups.insert(0, leading)
        digits = ",".join((*groups, last_group))
    fraction = f".{paise:02d}" if paise else ""
    return f"₹{digits}{fraction}"
