from app.modules.settings.settings_service import (
    get_setting,
    save_setting,
)
from app.modules.tuition.payment_service import (
    generate_monthly_dues,
    generate_past_monthly_dues,
    preview_missing_past_dues,
    repair_payment_allocations,
)


def run_startup_repairs():
    """Run one-time data repairs at startup if not yet applied."""

    if get_setting("payment_allocations_repaired", "false") != "true":
        repair_payment_allocations()
        save_setting("payment_allocations_repaired", "true")


def generate_startup_monthly_dues(
    current_month=None,
    confirm_past_dues=None,
):
    """Create missing monthly dues on startup after confirming past months."""

    preview = preview_missing_past_dues(current_month)

    if preview["dues_count"] > 0:
        due_word = "due" if preview["dues_count"] == 1 else "dues"
        message = (
            f"There are {preview['dues_count']} missing monthly fee "
            f"{due_word} from past months totaling "
            f"₹{preview['total_amount']:,}.\n\n"
            "Do you want to create these past dues now?\n"
            "Existing dues will not be changed."
        )

        should_create = (
            confirm_past_dues(
                "Missing Past Monthly Dues",
                message,
            )
            if confirm_past_dues is not None
            else False
        )

        if should_create:
            generate_past_monthly_dues(current_month)

    generate_monthly_dues(current_month)
