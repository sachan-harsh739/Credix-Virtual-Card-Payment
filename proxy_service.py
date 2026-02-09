import random
import secrets
from datetime import datetime, timedelta

class ProxyService:
    """
    Handles logic for Credix Proxy Payment simulations:
    - Virtual Card Generation (Luhn)
    - Loan EMI Calculation
    - OTP Simulation
    """

    @staticmethod
    def generate_luhn_card(bin_prefix='5432'):
        """Generates a valid 16-digit card number using Luhn algorithm"""
        # Start with BIN (Bank Identification Number)
        card = [int(d) for d in bin_prefix]
        
        # Generate random digits for the next 11 digits (total 15 so far)
        # We need 15 digits total before checksum
        while len(card) < 15:
            card.append(random.randint(0, 9))

        # Calculate Checksum
        checksum = 0
        odd_digits = card[-1::-2]
        even_digits = card[-2::-2]
        
        checksum += sum(odd_digits)
        
        for d in even_digits:
            checksum += sum(divmod(d * 2, 10))
            
        check_digit = (10 - (checksum % 10)) % 10
        card.append(check_digit)
        
        return "".join(map(str, card))

    @staticmethod
    def generate_expiry():
        """Generates a future expiry date (3-5 years)"""
        future_year = datetime.now().year + random.randint(3, 5)
        month = random.randint(1, 12)
        return f"{month:02d}/{str(future_year)[-2:]}"

    @staticmethod
    def generate_cvv():
        return str(random.randint(100, 999))

    @staticmethod
    def calculate_emi(principal, rate, tenure_months):
        """
        Calculates EMI using standard formula:
        E = P * r * (1+r)^n / ((1+r)^n - 1)
        """
        if tenure_months == 0: return 0
        
        r = rate / (12 * 100) # Monthly interest rate
        n = tenure_months
        
        emi = (principal * r * pow(1 + r, n)) / (pow(1 + r, n) - 1)
        return round(emi, 2)

    @staticmethod
    def generate_otp():
        """Generates a 4-digit OTP"""
        return str(random.randint(1000, 9999))

    @staticmethod
    def get_bank_presets():
        """Returns preset visual/data configs for supported banks"""
        return {
            'SBI': {'bin': '4591', 'network': 'Visa', 'color': '#005CA8'},
            'HDFC': {'bin': '5432', 'network': 'MasterCard', 'color': '#002D62'},
            'ICICI': {'bin': '4477', 'network': 'Visa', 'color': '#F37E20'},
            'AXIS': {'bin': '4361', 'network': 'Visa Signature', 'color': '#8B0E31'},
            'KOTAK': {'bin': '4055', 'network': 'Visa', 'color': '#ED1C24'},
            'IDFC': {'bin': '4213', 'network': 'Visa', 'color': '#9D2235'},
            'HSBC': {'bin': '5134', 'network': 'MasterCard', 'color': '#DB0011'},
        }
