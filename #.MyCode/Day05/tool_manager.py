from tools import generate_password, get_current_time, read_text_file, roll_dice


def execute_tool(user_input):
    text = user_input.lower()

    if "time" in text or "clock" in text:
        return get_current_time()
    elif "dice" in text or "die" in text:
        return "You rolled a " + str(roll_dice())
    elif "password" in text:
        return generate_password()
    return None