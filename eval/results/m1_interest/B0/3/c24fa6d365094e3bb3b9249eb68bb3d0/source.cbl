      * SPDX-License-Identifier: MIT
      * Self-written TwinRun reference batch, not an imported benchmark.
       IDENTIFICATION DIVISION.
       PROGRAM-ID. INTEREST-BATCH.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCOUNTS ASSIGN TO "input.dat"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS INPUT-STATUS.
           SELECT STATEMENTS ASSIGN TO "output.dat"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS OUTPUT-STATUS.
       DATA DIVISION.
       FILE SECTION.
       FD ACCOUNTS.
       COPY "account.cpy".
       FD STATEMENTS.
       COPY "statement.cpy".
       WORKING-STORAGE SECTION.
       01 INPUT-STATUS PIC XX.
       01 OUTPUT-STATUS PIC XX.
       01 EOF-FLAG PIC X VALUE "N".
       01 BALANCE-AMOUNT PIC S9(5)V99 COMP-3.
       01 INTEREST-AMOUNT PIC S9(3)V99 COMP-3.
       01 NEW-BALANCE PIC S9(5)V99 COMP-3.
       01 UNSIGNED-INTEREST PIC 9(3)V99.
       PROCEDURE DIVISION.
       MAIN.
           PERFORM OPEN-FILES
           PERFORM READ-ACCOUNT
           PERFORM UNTIL EOF-FLAG = "Y"
               PERFORM CALCULATE-STATEMENT
               PERFORM WRITE-STATEMENT
               PERFORM READ-ACCOUNT
           END-PERFORM
           CLOSE ACCOUNTS STATEMENTS
           STOP RUN.
       OPEN-FILES.
           OPEN INPUT ACCOUNTS
           IF INPUT-STATUS NOT = "00"
               MOVE 12 TO RETURN-CODE
               STOP RUN
           END-IF
           OPEN OUTPUT STATEMENTS
           IF OUTPUT-STATUS NOT = "00"
               MOVE 12 TO RETURN-CODE
               STOP RUN
           END-IF.
       READ-ACCOUNT.
           READ ACCOUNTS
               AT END MOVE "Y" TO EOF-FLAG
           END-READ
           IF INPUT-STATUS NOT = "00" AND NOT = "10"
               MOVE 12 TO RETURN-CODE
               STOP RUN
           END-IF.
       CALCULATE-STATEMENT.
           INITIALIZE STATEMENT-RECORD
           MOVE IN-ID TO OUT-ID
           MOVE IN-NAME TO OUT-NAME
           MOVE "A" TO OUT-STATUS
           MOVE IN-BALANCE TO BALANCE-AMOUNT
           IF IN-SIGN = "-"
               COMPUTE BALANCE-AMOUNT = 0 - BALANCE-AMOUNT
           END-IF
           MOVE ZERO TO INTEREST-AMOUNT
           COMPUTE INTEREST-AMOUNT ROUNDED =
               BALANCE-AMOUNT * IN-RATE
               ON SIZE ERROR MOVE "O" TO OUT-STATUS
           END-COMPUTE
           MOVE BALANCE-AMOUNT TO NEW-BALANCE
           COMPUTE NEW-BALANCE = BALANCE-AMOUNT + INTEREST-AMOUNT
               ON SIZE ERROR MOVE "B" TO OUT-STATUS
           END-COMPUTE
           MOVE INTEREST-AMOUNT TO UNSIGNED-INTEREST
           MOVE INTEREST-AMOUNT TO OUT-INTEREST
           MOVE NEW-BALANCE TO OUT-BALANCE
           MOVE UNSIGNED-INTEREST TO OUT-UNSIGNED
           PERFORM ADVANCE-LEGACY-DATE.
       ADVANCE-LEGACY-DATE.
      * This legacy rule increments a number, NOT a calendar date.
      * Preserve its December 32 / February 30 behavior in translation.
           COMPUTE OUT-NEXT-DATE = IN-DATE + 1
           IF IN-DATE < 19000101 OR IN-DATE > 20991231
               MOVE "D" TO OUT-STATUS
           END-IF.
       WRITE-STATEMENT.
           WRITE STATEMENT-RECORD
           IF OUTPUT-STATUS NOT = "00"
               MOVE 12 TO RETURN-CODE
               STOP RUN
           END-IF.
