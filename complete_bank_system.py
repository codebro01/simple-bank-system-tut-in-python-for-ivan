import json
import os
import random
from datetime import datetime, date


# ---------------------------------------------------------------
# Custom error
# ---------------------------------------------------------------
class InsufficientFundsError(Exception):
    """Raised when someone tries to take out more than they have."""
    pass


# ---------------------------------------------------------------
# One person's account
# ---------------------------------------------------------------
class BankAccount:
    DAILY_LIMIT = 500
    LOAN_LIMIT = 1000
    LOAN_INTEREST_RATE = 0.10
    def __init__(self, account_number, owner, pin, balance=0):
        self.account_number = account_number
        self.owner = owner
        self.pin = pin
        self.balance = balance
        self.transactions = []   # list of text lines
        self.withdrawn_today = 0
        self.last_withdrawal_date = str(date.today())
        self.loan_balance = 0


    def _record(self, kind, amount):
        time = datetime.now().strftime("%Y-%m-%d %H:%M")
        line = f"{time} | {kind} | {amount:,.2f} | balance {self.balance:,.2f}"
        self.transactions.append(line)

    def _reset_daily_total_if_new_day(self):
        today = str(date.today())
        if self.last_withdrawal_date != today:
            self.withdrawn_today = 0
            self.last_withdrawal_date = today

    def deposit(self, amount, kind="DEPOSIT"):
        if amount <= 0:
            raise ValueError("Amount must be greater than zero.")
        self.balance += amount
        self._record(kind, amount)

    def withdraw(self, amount, kind="WITHDRAW"):
        if amount <= 0:
            raise ValueError("Amount must be greater than zero.")
        if amount > self.balance:
            raise InsufficientFundsError("Not enough money in your account.")
        if kind == "WITHDRAW":
            self._reset_daily_total_if_new_day()
            remaininig = self.DAILY_LIMIT - self.withdrawn_today
            if amount > remaininig:
                raise  ValueError(
                    f"Daily Limit Exceeded, you can still withdraw {remaininig:,.2f} today"
                )
            self.withdrawn_today += amount
        self.balance -= amount
        self._record(kind, amount)

    def check_pin(self, pin):
        return self.pin == pin

    def change_pin(self, old_pin, new_pin):
        if not self.check_pin(old_pin):
            raise ValueError("Old pin is incorrect")
        if not (new_pin.isdigit() and len(new_pin) == 4):
            raise ValueError("New pin must be exactly 4 digits")
        if new_pin  == old_pin:
            raise ValueError("New pin must be different from old pin")
        self.pin = new_pin

    def take_loan(self, amount):
        if amount < 0:
            raise ValueError("Amount must be greater than zero")
        if self.loan_balance > 0:
            raise ValueError("You must pay your existing loan first")
        if amount > self.LOAN_LIMIT:
            raise ValueError(f"The maximum loan is {self.LOAN_LIMIT:,.2f}.")
        self.deposit(amount, "LOAN RECEIVED")
        self.loan_balance = round(amount * (1 + self.LOAN_INTEREST_RATE), 2)

    def repay_loan(self, amount):
        if self.loan_balance <= 0:
            raise ValueError("You do not have a loan")
        payment = min(amount, self.loan_balance)
        self.withdraw(payment, "LOAN REPAYMENT")
        self.loan_balance = round(self.loan_balance - payment, 2)
        return payment



    def mini_statement(self, count=5):
        return self.transactions[-count:]

    # --- saving and loading ---
    def to_dict(self):
        return {
            "account_number": self.account_number,
            "owner": self.owner,
            "pin": self.pin,
            "balance": self.balance,
            "transactions": self.transactions,
            "loan_balance": self.loan_balance
        }

    @classmethod
    def from_dict(cls, data):
        account = cls(
            data["account_number"],
            data["owner"],
            data["pin"],
            data["balance"],
        )
        account.transactions = data["transactions"]
        account.loan_balance = data.get("loan_balance", 0)
        return account


# ---------------------------------------------------------------
# The bank that holds all accounts
# ---------------------------------------------------------------
class Bank:

    TRANSFER_FEE = .50
    def __init__(self):
        self.accounts = {}   # account_number -> BankAccount

    def create_account(self, owner, pin, opening_balance=0):
        number = str(random.randint(1000000000, 9999999999))
        while number in self.accounts:       # make sure it is unique
            number = str(random.randint(1000000000, 9999999999))

        account = BankAccount(number, owner, pin)
        if opening_balance > 0:
            account.deposit(opening_balance)
        self.accounts[number] = account
        return account

    def find_account(self, number):
        return self.accounts.get(number)     # None if not found

    def transfer(self, from_number, to_number, amount):
        if from_number == to_number:
            raise ValueError("You cannot transfer to the same account.")

        sender = self.find_account(from_number)
        receiver = self.find_account(to_number)
        if receiver is None:
            raise ValueError("Receiving account not found.")
        total_needed = amount + self.TRANSFER_FEE
        if total_needed > sender.balance:
            raise InsufficientFundsError(
                f"Not enough money. You need {total_needed:,.2f}"
            )


        sender.withdraw(amount, "TRANSFER OUT")
        sender.withdraw(self.TRANSFER_FEE, "TRANSFER FEE")
        receiver.deposit(amount, "TRANSFER IN")

    def total_money(self):
        return sum(acc.balance for acc in self.accounts.values())

    # --- saving and loading ---
    def save(self, filename):
        data = [acc.to_dict() for acc in self.accounts.values()]
        with open(filename, "w") as f:
            json.dump(data, f, indent=2)

    def load(self, filename):
        if not os.path.exists(filename):
            return   # first run, nothing to load
        with open(filename, "r") as f:
            data = json.load(f)
        for item in data:
            acc = BankAccount.from_dict(item)
            self.accounts[acc.account_number] = acc


# ---------------------------------------------------------------
# Helper: keep asking until the user types a real number
# ---------------------------------------------------------------
def get_amount(prompt):
    while True:
        try:
            return float(input(prompt))
        except ValueError:
            print("Please enter a valid number.")


# ---------------------------------------------------------------
# The ATM screen the user talks to
# ---------------------------------------------------------------
class ATM:
    MAX_ATTEMPTS = 3

    def __init__(self, bank):
        self.bank = bank

    def run(self):
        while True:
            print("\n=== WELCOME TO PYBANK ATM ===")
            print("1. Create account")
            print("2. Login")
            print("3. Exit")
            choice = input("Choose: ").strip()

            if choice == "1":
                self.create_account()
            elif choice == "2":
                account = self.login()
                if account:
                    self.account_menu(account)
            elif choice == "3":
                print("Goodbye!")
                break
            else:
                print("Invalid choice.")

    def create_account(self):
        owner = input("Full name: ").strip()
        if not owner:
            print("Name cannot be empty.")
            return

        try:
            age = int(input("Your age: "))
        except ValueError:
            print("Please enter age")
            return
        if age < 13:
            print("Sorry please you must be at least 13 years old to create an account!!!")
            return

        pin = input("Choose a 4-digit PIN: ").strip()
        if not (pin.isdigit() and len(pin) == 4):
            print("PIN must be exactly 4 digits.")
            return
        account = self.bank.create_account(owner, pin)
        print(f"Account created! Your account number is {account.account_number}")

    def login(self):
        number = input("Account number: ").strip()
        account = self.bank.find_account(number)
        if account is None:
            print("Account not found.")
            return None

        for attempt in range(self.MAX_ATTEMPTS):
            pin = input("Enter PIN: ").strip()
            if account.check_pin(pin):
                return account
            left = self.MAX_ATTEMPTS - attempt - 1
            print(f"Wrong PIN. {left} tries left.")

        print("Too many wrong attempts. Card blocked.")
        return None

    def account_menu(self, account):
        while True:
            print(f"\nHello, {account.owner}")
            print("1. Check balance")
            print("2. Deposit")
            print("3. Withdraw")
            print("4. Transfer")
            print("5. Mini statement")
            print("6. Change Pin")
            print("7. Take a loan")
            print("8. Repay loan")
            print("9. Logout")

            choice = input("Choose: ").strip()

            try:
                if choice == "1":
                    print(f"Balance: {account.balance:,.2f}")
                    if account.loan_balance > 0:
                        print(f"Loan owed: {account.loan_balance:,.2f}")
                elif choice == "2":
                    account.deposit(get_amount("Amount to deposit: "))
                    print("Deposit successful.")
                elif choice == "3":
                    account.withdraw(get_amount("Amount to withdraw: "))
                    print("Please take your cash.")
                elif choice == "4":
                    to_number = input("Receiver account number: ").strip()
                    amount = get_amount("Amount to transfer: ")
                    fee = self.bank.TRANSFER_FEE
                    print(f"A transfer fee of {fee:,.2f} applies. Total: {amount + fee:,.2f}")
                    confirm = input("Continue? (y/n)").strip().lower()
                    if confirm == "y":
                        self.bank.transfer(account.account_number, to_number, amount)
                        print("Transfer successful.")
                    else:
                        print("The individual canceled the transfer because he/she doesn't want to pay transfer fee")
                elif choice == "5":
                    statement = account.mini_statement()
                    if not statement:
                        print("No transactions yet.")
                    for line in statement:
                        print(line)
                elif choice == "6":
                    old_pin = input("Enter current PIN: ").strip()
                    new_pin = input("Enter new 4 digits PIN: ").strip()
                    confirm = input ("Confirm new PIN: ").strip()
                    if new_pin != confirm:
                        print("PINS do no match")
                    else:
                        account.change_pin(old_pin, new_pin)
                        print("Pin Changed Successfully!!!!")
                elif choice == "7":
                    amount = get_amount("Loan amount: ")
                    total = amount * (1 + account.LOAN_INTEREST_RATE)
                    print(f"You will need to repay {total:,.2f}.")
                    confirm = input("Take the loan? (y/n): ").strip().lower()
                    if confirm == "y":
                        account.take_loan(amount)
                        print("Loan approved. The money is now in your account")
                    else:
                        print("Loan cancelled")

                elif choice == "8":
                    print(f"You owe {account.loan_account:,.2f}")
                    paid = account.repay_loan(get_amount("Amount to pay: "))
                    print(f"Paid {paid:,.2f}. You still owe  {account.loan_balance:,.2f}.")

                elif choice == "9":
                    print("Logged out.")
                    break
                else:
                    print("Invalid choice.")
            except (ValueError, InsufficientFundsError) as error:
                print(f"Error: {error}")


# ---------------------------------------------------------------
# Start the program
# ---------------------------------------------------------------
def main():
    bank = Bank()
    bank.load("bank_data.json")
    atm = ATM(bank)
    atm.run()
    bank.save("bank_data.json")


if __name__ == "__main__":
    main()
#Stop the account number from starting with 000. Let it generate totally random 10 digits
"""
Assignment. 
1. Add an age property and make sure that users who are not up to 12 years cannot create an account.
account creation should be restricted to only age 12 and above.

2. Classwork
   Create a change pin functionality. 

3. Assignment
  Add a daily withdrawal limit of 500 usd to the bank system, in order words no customer should be able to withdraw over 500 usd a day from the bank. 

4. Add a transfer fee, in other words charge a small amount per transfer, taken from the sender. 
"""

