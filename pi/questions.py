from settings import load_json


def load_questions(file_name):
    questions = load_json(file_name)
    if len(questions) < 20:
        raise ValueError(f'{file_name}: treba najmanje 20 pitanja, a ima ih {len(questions)}')
    for question in questions:
        # svako pitanje mora da ima odgovore A, B, C i D i jedan od njih je tacan
        if list(question['odgovori']) != ['A', 'B', 'C', 'D'] or question['tacan'] not in question['odgovori']:
            raise ValueError(f'{file_name}: neispravno pitanje "{question["pitanje"]}"')
    return questions


def answers_text(question):
    return ' '.join(f'{letter}:{text}' for letter, text in question['odgovori'].items())
