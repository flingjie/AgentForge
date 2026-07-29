def escape_html(text: str) -> str:
    """Escape HTML special characters."""
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    return text


def markdown_to_html(md: str) -> str:
    """Convert markdown to HTML."""
    # Split input into lines
    lines = md.split("\n")
    result = []
    paragraph = []
    
    def process_paragraph():
        """Process accumulated paragraph lines and return HTML."""
        if not paragraph:
            return ""
        text = " ".join(paragraph)
        # Process inline elements
        text = process_inline(text)
        return f"<p>{text}</p>"
    
    def process_inline(text: str) -> str:
        """Process inline markdown elements."""
        # escaping first
        text = escape_html(text)
        
        # Process inline code first (to avoid interference with other markers)
        while "`" in text:
            start = text.find("`")
            end = text.find("`", start + 1)
            if end != -1:
                code_content = text[start + 1:end]
                text = text[:start] + f"<code>{code_content}</code>" + text[end + 1:]
            else:
                break
        
        # Process bold (**text**)
        while "**" in text:
            start = text.find("**")
            end = text.find("**", start + 2)
            if end != -1:
                bold_content = text[start + 2:end]
                text = text[:start] + f"<strong>{bold_content}</strong>" + text[end + 2:]
            else:
                break
        
        # Process italic (*text*) - but not inside **bold**
        # We need to be careful here to not match ** as *
        temp_text = text
        i = 0
        result_text = ""
        while i < len(temp_text):
            if temp_text[i:i+2] == "**":
                # Find the closing **
                end_bold = temp_text.find("**", i + 2)
                if end_bold != -1:
                    result_text += temp_text[i:end_bold + 2]
                    i = end_bold + 2
                    continue
            if temp_text[i] == "*":
                # Check if this is part of **, if so skip
                if i > 0 and temp_text[i-1] == "*":
                    result_text += temp_text[i]
                    i += 1
                    continue
                if i + 1 < len(temp_text) and temp_text[i+1] == "*":
                    result_text += temp_text[i]
                    i += 1
                    continue
                # Find closing *
                end = i + 1
                while end < len(temp_text) and temp_text[end] != "*":
                    end += 1
                if end < len(temp_text):
                    italic_content = temp_text[i+1:end]
                    result_text += f"<em>{italic_content}</em>"
                    i = end + 1
                    continue
            result_text += temp_text[i]
            i += 1
        text = result_text
        
        # Process links [text](url)
        while "[" in text and "]" in text:
            start = text.find("[")
            mid = text.find("]", start)
            if mid != -1 and mid + 1 < len(text) and text[mid + 1] == "(":
                end = text.find(")", mid + 2)
                if end != -1:
                    link_text = text[start + 1:mid]
                    url = text[mid + 2:end]
                    text = text[:start] + f'<a href="{url}">{link_text}</a>' + text[end + 1:]
                else:
                    break
            else:
                break
        
        return text
    
    for line in lines:
        # Check for headings
        if line.startswith("#"):
            # Count heading level
            level = 0
            for char in line:
                if char == "#":
                    level += 1
                else:
                    break
            
            if level <= 6:
                # Extract heading text (after # and space)
                heading_text = line[level:].lstrip()
                heading_text = process_inline(heading_text)
                result.append(f"<h{level}>{heading_text}</h{level}>")
                paragraph = []
        elif line.strip() == "":
            # Empty line - process accumulated paragraph
            if paragraph:
                result.append(process_paragraph())
                paragraph = []
        else:
            # Regular text - accumulate for paragraph
            paragraph.append(line)
    
    # Process any remaining paragraph
    if paragraph:
        result.append(process_paragraph())
    
    return "\n".join(result)
