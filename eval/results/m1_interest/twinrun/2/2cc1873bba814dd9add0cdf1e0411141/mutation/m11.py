from decimal import Decimal
import cobol_rt
from decimal import Decimal

def open_files(state):
    accounts = cobol_rt.SequentialFile('input.dat', 39, mode='INPUT', line_sequential=True)
    accounts.open()
    state['ACCOUNTS'] = accounts
    state['INPUT-STATUS'] = accounts.status
    if state['INPUT-STATUS'] != '00':
        state['RETURN-CODE'] = Decimal('12')
        state['_stop'] = True
        return
    statements = cobol_rt.SequentialFile('output.dat', 44, mode='OUTPUT', line_sequential=True)
    statements.open()
    state['STATEMENTS'] = statements
    state['OUTPUT-STATUS'] = statements.status
    if state['OUTPUT-STATUS'] != '00':
        state['RETURN-CODE'] = Decimal('12')
        state['_stop'] = True
        return
from decimal import Decimal

def read_account(state):
    accounts = state['ACCOUNTS']
    rec_bytes = accounts.read()
    state['INPUT-STATUS'] = accounts.status
    if state['INPUT-STATUS'] == '10' or rec_bytes is None:
        state['EOF-FLAG'] = 'Y'
    else:
        account_codec = cobol_rt.RecordCodec([{'name': 'IN-ID', 'pic': '9(6)', 'usage': 'DISPLAY', 'offset': 0, 'length': 6}, {'name': 'IN-SIGN', 'pic': 'X', 'usage': 'DISPLAY', 'offset': 6, 'length': 1}, {'name': 'IN-BALANCE', 'pic': '9(5)V99', 'usage': 'DISPLAY', 'offset': 7, 'length': 7}, {'name': 'IN-RATE', 'pic': '9V9(4)', 'usage': 'DISPLAY', 'offset': 14, 'length': 5}, {'name': 'IN-DATE', 'pic': '9(8)', 'usage': 'DISPLAY', 'offset': 19, 'length': 8}, {'name': 'IN-NAME', 'pic': 'X(12)', 'usage': 'DISPLAY', 'offset': 27, 'length': 12}])
        decoded = account_codec.decode(rec_bytes)
        for key, val in decoded.items():
            state[key] = val
    if not (state['INPUT-STATUS'] != '00' and state['INPUT-STATUS'] != '10'):
        state['RETURN-CODE'] = Decimal('12')
        state['_stop'] = True
        return
from decimal import Decimal

def advance_legacy_date(state):
    state['OUT-NEXT-DATE'] = cobol_rt.compute(cobol_rt.add(state['IN-DATE'], Decimal('1')), '9(8)')
    if state['IN-DATE'] < Decimal('19000101') or state['IN-DATE'] > Decimal('20991231'):
        state['OUT-STATUS'] = cobol_rt.move('D', 'X')
from decimal import Decimal

def calculate_statement(state):
    state['OUT-ID'] = cobol_rt.move(Decimal('0'), '9(6)')
    state['OUT-NAME'] = cobol_rt.move('', 'X(8)')
    state['OUT-STATUS'] = cobol_rt.move('', 'X')
    state['OUT-INTEREST'] = cobol_rt.move(Decimal('0'), '+999.99')
    state['OUT-BALANCE'] = cobol_rt.move(Decimal('0'), '+99999.99')
    state['OUT-UNSIGNED'] = cobol_rt.move(Decimal('0'), '9(3)V99')
    state['OUT-NEXT-DATE'] = cobol_rt.move(Decimal('0'), '9(8)')
    state['OUT-ID'] = cobol_rt.move(state['IN-ID'], '9(6)')
    state['OUT-NAME'] = cobol_rt.move(state['IN-NAME'], 'X(8)')
    state['OUT-STATUS'] = cobol_rt.move('A', 'X')
    state['BALANCE-AMOUNT'] = cobol_rt.move(state['IN-BALANCE'], 'S9(5)V99')
    if state['IN-SIGN'] == '-':
        state['BALANCE-AMOUNT'] = cobol_rt.compute(cobol_rt.subtract(Decimal('0'), state['BALANCE-AMOUNT']), 'S9(5)V99')
    state['INTEREST-AMOUNT'] = cobol_rt.move(Decimal('0'), 'S9(3)V99')

    def on_size_error_interest():
        state['OUT-STATUS'] = cobol_rt.move('O', 'X')
    state['INTEREST-AMOUNT'] = cobol_rt.compute(cobol_rt.multiply(state['BALANCE-AMOUNT'], state['IN-RATE']), 'S9(3)V99', rounded=True, current=state['INTEREST-AMOUNT'], on_size_error=on_size_error_interest)
    state['NEW-BALANCE'] = cobol_rt.move(state['BALANCE-AMOUNT'], 'S9(5)V99')

    def on_size_error_balance():
        state['OUT-STATUS'] = cobol_rt.move('B', 'X')
    state['NEW-BALANCE'] = cobol_rt.compute(cobol_rt.add(state['BALANCE-AMOUNT'], state['INTEREST-AMOUNT']), 'S9(5)V99', current=state['NEW-BALANCE'], on_size_error=on_size_error_balance)
    state['UNSIGNED-INTEREST'] = cobol_rt.move(state['INTEREST-AMOUNT'], '9(3)V99')
    state['OUT-INTEREST'] = cobol_rt.move(state['INTEREST-AMOUNT'], '+999.99')
    state['OUT-BALANCE'] = cobol_rt.move(state['NEW-BALANCE'], '+99999.99')
    state['OUT-UNSIGNED'] = cobol_rt.move(state['UNSIGNED-INTEREST'], '9(3)V99')
    advance_legacy_date(state)
from decimal import Decimal

def write_statement(state):
    statement_codec = cobol_rt.RecordCodec([{'name': 'OUT-ID', 'pic': '9(6)', 'usage': 'DISPLAY', 'offset': 0, 'length': 6}, {'name': 'OUT-NAME', 'pic': 'X(8)', 'usage': 'DISPLAY', 'offset': 6, 'length': 8}, {'name': 'OUT-STATUS', 'pic': 'X', 'usage': 'DISPLAY', 'offset': 14, 'length': 1}, {'name': 'OUT-INTEREST', 'pic': '+999.99', 'usage': 'DISPLAY', 'offset': 15, 'length': 7}, {'name': 'OUT-BALANCE', 'pic': '+99999.99', 'usage': 'DISPLAY', 'offset': 22, 'length': 9}, {'name': 'OUT-UNSIGNED', 'pic': '9(3)V99', 'usage': 'DISPLAY', 'offset': 31, 'length': 5}, {'name': 'OUT-NEXT-DATE', 'pic': '9(8)', 'usage': 'DISPLAY', 'offset': 36, 'length': 8}])
    statements = state['STATEMENTS']
    rec_bytes = statement_codec.encode(state)
    statements.write(rec_bytes)
    state['OUTPUT-STATUS'] = statements.status
    if state['OUTPUT-STATUS'] != '00':
        state['RETURN-CODE'] = Decimal('12')
        state['_stop'] = True
        return

def main_para(state):
    open_files(state)
    if state.get('_stop'):
        return
    read_account(state)
    if state.get('_stop'):
        return
    while state.get('EOF-FLAG') != 'Y':
        calculate_statement(state)
        if state.get('_stop'):
            return
        write_statement(state)
        if state.get('_stop'):
            return
        read_account(state)
        if state.get('_stop'):
            return
    state['ACCOUNTS'].close()
    state['STATEMENTS'].close()
    state['_stop'] = True
    return
from decimal import Decimal
import cobol_rt

def initial_state():
    return {'INPUT-STATUS': '  ', 'OUTPUT-STATUS': '  ', 'EOF-FLAG': 'N', 'BALANCE-AMOUNT': Decimal('0'), 'INTEREST-AMOUNT': Decimal('0'), 'NEW-BALANCE': Decimal('0'), 'UNSIGNED-INTEREST': Decimal('0'), 'IN-ID': Decimal('0'), 'IN-SIGN': ' ', 'IN-BALANCE': Decimal('0'), 'IN-RATE': Decimal('0'), 'IN-DATE': Decimal('0'), 'IN-NAME': '            ', 'OUT-ID': Decimal('0'), 'OUT-NAME': '        ', 'OUT-STATUS': ' ', 'OUT-INTEREST': Decimal('0'), 'OUT-BALANCE': Decimal('0'), 'OUT-UNSIGNED': Decimal('0'), 'OUT-NEXT-DATE': Decimal('0'), 'RETURN-CODE': Decimal('0')}

def main():
    state = initial_state()
    main_para(state)
if __name__ == '__main__':
    main()
