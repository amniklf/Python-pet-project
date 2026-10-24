def between_markers(text: str, begin: str, end: str) -> str:
    start_pos = text.find(begin)
    end_pos = text.find(end)

    if start_pos == -1 and end_pos == -1:
        return text
    
    if start_pos == -1:
        return text[:end_pos]
    
    if end_pos == -1:
        return text[start_pos + len(begin):]
    
    if end_pos < start_pos:
        return ""
    
    return text[start_pos + len(begin):end_pos]


print("Example:")
print(between_markers("What is >apple<", ">", "<"))

assert between_markers("What is >apple<", ">", "<") == "apple"
assert between_markers("<head><title>My new site</title></head>", "<title>", "</title>") == "My new site"
assert between_markers("No[/b] hi", "[b]", "[/b]") == "No"
assert between_markers("No [b]hi", "[b]", "[/b]") == "hi"
assert between_markers("No hi", "[b]", "[/b]") == "No hi"
assert between_markers("No <hi>", ">", "<") == ""

print("The mission is done! Click 'Check Solution' to earn rewards!")