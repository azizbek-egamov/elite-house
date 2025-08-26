import math
import logging

logger = logging.getLogger(__name__)

class PriceCalculator:
    """
    Narx hisoblash uchun utility class (faqat float bilan ishlaydi)
    """

    @staticmethod
    def parse_price_input(price_input):
        if not price_input:
            return 0.0

        if isinstance(price_input, str):
            price_str = price_input.replace(" ", "").replace(",", ".")
            try:
                return float(price_str)
            except ValueError:
                return 0.0

        try:
            return float(price_input)
        except (ValueError, TypeError):
            return 0.0

    @staticmethod
    def calculate_total_price(area, price_per_m2):
        if not area or not price_per_m2:
            return 0.0

        total = float(area) * float(price_per_m2)

        # 1000 so'mga tepaga qarab yaxlitlash
        total = math.ceil(total / 1000) * 1000
        return total

    @staticmethod
    def calculate_remaining_balance(total_price, initial_payment):
        return max(0.0, float(total_price) - float(initial_payment))

    @staticmethod
    def calculate_monthly_payment(remaining_amount, months):
        if not months or months <= 0:
            return 0.0

        monthly = float(remaining_amount) / months
        return math.ceil(monthly / 1000) * 1000

    @staticmethod
    def calculate_monthly_payment_by_area(total_price, initial_payment, area, months):
        if not months or months <= 0 or not area or area <= 0:
            return 0.0

        remaining_amount = PriceCalculator.calculate_remaining_balance(total_price, initial_payment)

        monthly_per_m2 = remaining_amount / (float(area) * months)
        monthly = monthly_per_m2 * float(area)

        return math.ceil(monthly / 1000) * 1000

    @staticmethod
    def validate_payment_data(total_price, initial_payment, months):
        errors = []

        if total_price <= 0:
            errors.append("Umumiy narx 0 dan katta bo'lishi kerak.")
        if initial_payment < 0:
            errors.append("Boshlang'ich to'lov manfiy bo'lishi mumkin emas.")
        if initial_payment > total_price:
            errors.append("Boshlang'ich to'lov umumiy narxdan katta bo'lishi mumkin emas.")
        if months < 0:
            errors.append("To'lov muddati manfiy bo'lishi mumkin emas.")

        return errors

    @staticmethod
    def format_price_display(price):
        if not price:
            return "0"

        try:
            return f"{int(price):,}".replace(",", " ")
        except:
            return "0"


# Qo‘llab-quvvatlovchi global funksiyalar
def calculate_precise_total_price(area, price_per_m2):
    return PriceCalculator.calculate_total_price(area, price_per_m2)

def format_price_for_display(price):
    return PriceCalculator.format_price_display(price)

def parse_price_from_input(price_str):
    return PriceCalculator.parse_price_input(price_str)
