from modules.visual import result_card


def result_event(result: dict) -> dict:
    card = result_card(result)
    change_type = result.get('change_type', 'new')
    changed = change_type == 'updated'
    return {
        'id': result.get('id'),
        'type': 'result',
        'title': f"Friday: {card['label']} {'yangilandi' if changed else 'topildi'}",
        'body': f"{result.get('query', '')} bo‘yicha {'o‘zgargan yangi ma’lumot' if changed else 'yangi ma’lumot'} topildi",
        'created': result.get('created'),
        'change_type': change_type,
        'visual': card,
    }
