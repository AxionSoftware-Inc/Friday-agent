from modules.visual import result_card


def result_event(result: dict) -> dict:
    card = result_card(result)
    return {
        'id': result.get('id'),
        'type': 'result',
        'title': f"Friday: {card['label']}",
        'body': f"{result.get('query', '')} bo‘yicha yangi ma’lumot topildi",
        'created': result.get('created'),
        'visual': card,
    }
