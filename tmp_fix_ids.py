import sys

file_path = r'c:\student_result_website\templates\examination.html'

with open(file_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
found_first = False
for line in lines:
    if 'name="subject" class="form-select bg-light fw-bold"' in line:
        if not found_first:
            new_lines.append(line.replace('name="subject"', 'name="subject" id="subjectSelectSchedule"'))
            found_first = True
        else:
            new_lines.append(line.replace('name="subject"', 'name="subject" id="subjectSelectResult"'))
    else:
        new_lines.append(line)

with open(file_path, 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Successfully updated IDs")
