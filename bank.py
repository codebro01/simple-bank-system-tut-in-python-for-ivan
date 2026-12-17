import json
import os
import random
from datetime import datetime

# Custom error (Insufficient funds error)
class InsufficientFundsError(Exception):
    """ Raised when someone tries to take out more than they have"""
    pass

# One persons account.
class BankAccount:
    def __init__(self, account_number, owner, pin, balance = 0):
        self.account_number = account_number
        self.owner = owner
        self.pin = pin
        self.balance = balance
        self.transactions = []

    def _records(self, kind, amount):
        time = datetime.now().strftime("%Y-%m-%d %H:%M")
        line = f"{time} | {kind} | {amount:,.2f} | balance: {self.balance: ,.2f}"
        self.transactions.append(line)


    def deposit(self, amount, kind = "DEPOSIT"):
        if amount <= 0:
            raise ValueError("Amount must be greater than zero")
        self.balance += amount
        self._records(kind, amount)

    def withdraw(self,amount, kind = "WITHDRAW"):
        if amount <= 0:
            raise ValueError("Amount must be greater than zero")
        if amount > self.balance:
            raise InsufficientFundsError("Insufficient Funds")
        self.balance -= amount
        self._records(kind, amount)

    def check_pin(self, pin):
        return self.pin == pin

    def min_statement(self, count = 5):
        return self.transactions[-count:]

    def to_dict(self):
        return {
            "account_number": self.account_number,
            "owner": self.owner,
            "pin": self.pin,
            "balance": self.balance,
            "transactions": self.transactions
        }

    @classmethod
    def from_dict(cls, data):
        account = cls(
            data["account_number"],
            data["owner"],
            data["pin"],
            data["balance"],
            data["transactions"]
        )
        account.transactions = data["transactions"]
        return account


class Bank:
    def __init__(self):
        self.accounts = {}

    def create_account(self, owner, pin, opening_balance = 0):
        number = "000" + str(random.randint(1000000, 9999999))
        while number in self.accounts:
            number = "000" + str(random.randint(1000000, 9999999))

        account = BankAccount(number, owner, pin)
        if opening_balance > 0:
            account.deposit(opening_balance)
        self.accounts[number] = account
        return account

    def find_account(self, number):
        return self.accounts.get(number) # None if no one found.

    def transfer(self, from_number, to_number, amount):
        if from_number == to_number:
            raise ValueError("You cannnot transfer to the same account")

        sender = self.find_account(from_number)
        receiver = self.find_account(to_number)
        if receiver is None:
            raise ValueError("Receiver account not found")
        sender.withdraw(amount, "TRANSFER OUT")
        receiver.deposit(amount, "TRANSFER IN")

    def total_money(self):
        return sum(acc.balance for acc in self.accounts.values())

    def save(self, filename):
        data = [acc.toDict() for acc in self.accounts.values()]
        with open(filename, "w") as f:
            json.dump(data, f, indent = 2)

    def load(self, filename):
        if not os.path.exists(filename):
            return
        with open(filename, "r") as f:
            data = json.load(f)
        for item in data:
            acc = BankAccount.from_dict(item)
            self.accounts[acc.account_number] = acc

def getAmount(prompt):
        while True:
            try:
                return float(input(prompt))
            except ValueError:
                print("Please enter a valid number")

class ATM:
    MAX_ATTEMPTS= 3

    def __init__(self, bank):
        self.bank = bank

    def run(self):
        while True:
            print("\n === welcome to Ivan Bank===")
            print("1. Create account")
            print("2. Login")
            print("3. Exit")
            choice = input("Choose: ").strip()

            if choice == "1":
                self.create_account()
            elif choice == "2":
                account= self.login()
                if account:
                    self.account_menu(account)
            elif choice == "3":
                print("Bye bye")
                break
            else:
                print("Invaid Choice")

    def create_account(self):
        owner = input("Full name: ").strip()
        if not owner:
            print("Namee cannot be empty")
            return
        pin = input("Choose 4 digit pin: ").strip()
        if not (pin.isdigit() and len(pin) == 4):
            print("PIN must be exactly 4 digits")
            return
        account = self.bank.create_account(owner, pin)
        print(f"Congratulations, account created and your account number is {account.account_number}")

    def login(self):
        number = input("Account number: ").strip()
        account = self.bank.find_account(number)
        if account == None:
            print("Account not found")
            return None

        for attempt in range(self.MAX_ATTEMPTS):
            pin = input("Enter pin: ").strip()
            if account.check_pin(pin):
                return account
            left = self.MAX_ATTEMPTS - attempt - 1
            print(f"Wrong pin {left} trials left")
        print("Too many attempts, card blocked")
        return None

    def account_menu(self, account):
        while True:
            print(f"\n  Hello {account.owner}")
            print("1. check balance")
            print("2. Deposit")
            print("3. Withdrawal")
            print("4. Transfer")
            print("5. Statement")
            print("6. logout")
            choice = input("Enter choice: ").strip()

            try:
                if choice == "1":
                    print(f"Balance: {account.balance}")
                elif choice == "2":
                    account.deposit(getAmount("Amount to deposit"))
                    print("Deposit Successful")
                elif choice == "3":
                    account.withdraw(get_amount("amount to withdraw: "))
                    print("Please take your cash")



