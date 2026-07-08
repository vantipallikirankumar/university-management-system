import sys
import re

file_path = r'c:\student_result_website\templates\examination.html'

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the thead messed up by the regex
thead_pattern = r'<thead class="table-light text-secondary">.*?</thead>'
correct_thead = '''<thead class="table-light text-secondary">
                            <tr>
                                {% if session['role'] == 'admin' %}
                                    <th class="ps-4">Branch/Sem</th>
                                    <th>Subject</th>
                                {% else %}
                                    <th class="ps-4">Subject</th>
                                {% endif %}
                                <th>Date</th>
                                <th>Timing</th>
                                <th>Room</th>
                                {% if session['role'] == 'student' %}
                                    <th class="text-center">Utility</th>
                                {% endif %}
                                {% if session['role'] == 'admin' %}
                                    <th class="text-center">Action</th>
                                {% endif %}
                            </tr>
                        </thead>'''

new_content = re.sub(thead_pattern, correct_thead, content, flags=re.DOTALL)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(new_content)

print("Successfully fixed Jinja2 UndefinedError by correcting the table header")
