import sys
import re

file_path = r'c:\student_result_website\templates\examination.html'

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Pattern to find the select blocks for subjects and replace their interior
# We look for the <select id="subjectSelect..."> tag we added and replace until </select>
pattern = r'(<select name="subject" id="subjectSelect(?:Schedule|Result)"[^>]*>)(.*?)(</select>)'

def replacer(match):
    start_tag = match.group(1)
    end_tag = match.group(3)
    return f'{start_tag}\n                            <option value="">Select Branch & Semester first</option>\n                        {end_tag}'

new_content = re.sub(pattern, replacer, content, flags=re.DOTALL)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(new_content)

print("Successfully cleaned up subject dropdowns and added placeholders")
