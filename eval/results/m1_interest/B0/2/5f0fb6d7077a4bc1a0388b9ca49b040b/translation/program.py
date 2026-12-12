import sys
from decimal import Decimal, ROUND_HALF_UP

def main():
    try:
        with open('input.dat', 'r', encoding='utf-8') as f_in:
            lines = f_in.readlines()
    except Exception:
        sys.exit(12)
    try:
        f_out = open('output.dat', 'w', encoding='utf-8')
    except Exception:
        sys.exit(12)
    for line in lines:
        line = line.rstrip('\r\n')
        if not line:
            continue
        if len(line) < 39:
            line = line.ljust(39)
        in_id_str = line[0:6]
        in_sign = line[6:7]
        in_balance_str = line[7:14]
        in_rate_str = line[14:19]
        in_date_str = line[19:27]
        in_name_str = line[27:39]
        try:
            in_id = int(in_id_str)
        except ValueError:
            in_id = 0
        balance_val = Decimal(in_balance_str) / Decimal(100)
        if in_sign == '-':
            balance_amount = -balance_val
        else:
            balance_amount = balance_val
        rate_val = Decimal(in_rate_str) / Decimal(10000)
        try:
            in_date = int(in_date_str)
        except ValueError:
            in_date = 0
        out_id_str = f'{in_id:06d}'
        out_name_str = in_name_str[:8].ljust(8)
        out_status = 'A'
        interest_amount = Decimal('0.00')
        raw_interest = (balance_amount * rate_val).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        if raw_interest > Decimal('999.99') or raw_interest < Decimal('-999.99'):
            out_status = 'O'
        else:
            interest_amount = raw_interest
        new_balance = balance_amount
        raw_new_balance = balance_amount + interest_amount
        if raw_new_balance > Decimal('99999.99') or raw_new_balance < Decimal('-99999.99'):
            out_status = 'B'
        else:
            new_balance = raw_new_balance
        unsigned_interest = abs(interest_amount)
        out_interest_str = f'{interest_amount:+07.2f}'
        out_balance_str = f'{new_balance:+09.2f}'
        unsigned_cents = int((unsigned_interest * Decimal(100)).quantize(Decimal('1')))
        out_unsigned_str = f'{unsigned_cents:05d}'
        next_date = in_date + 1
        out_next_date_str = f'{next_date:08d}'
        if in_date < 19000101 or in_date > 20991231:
            out_status = 'D'
        rec = f'{out_id_str}{out_name_str}{out_status}{out_interest_str}{out_balance_str}{out_unsigned_str}{out_next_date_str}\n'
        try:
            f_out.write(rec)
        except Exception:
            f_out.close()
            sys.exit(12)
    f_out.close()
if __name__ == '__main__':
    main()
