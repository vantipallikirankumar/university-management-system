import sys
import re

file_path = r'c:\student_result_website\templates\examination.html'

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Add table header Actions column
header_pattern = r'({% if session\[\'role\'\] == \'student\' %}<th class="text-center">Utility</th>{% endif %})'
header_replacement = r'\1\n                                {% if session[\'role\'] == \'admin\' %}<th class="text-center">Action</th>{% endif %}'
content = re.sub(header_pattern, header_replacement, content)

# Add table body Delete button
# Find the end of the row before </tr>
body_pattern = r'({% if session\[\'role\'\] == \'student\' %}.*?{% endif %})(\s*</tr>)'
body_replacement = r'''\1
                                {% if session['role'] == 'admin' %}
                                    <td class="align-middle pe-4 text-center">
                                        <a href="{{ url_for('exam.delete_exam_schedule', id=schedule['id']) }}" 
                                           class="btn btn-sm btn-outline-danger shadow-sm rounded-pill px-3 fw-bold"
                                           onclick="return confirm('Are you sure you want to delete this exam schedule?')">
                                            <i class="fas fa-trash-alt me-1"></i> Delete
                                        </a>
                                    </td>
                                {% endif %}\2'''

content = re.sub(body_pattern, body_replacement, content, flags=re.DOTALL)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Successfully added Delete button to examination table")
