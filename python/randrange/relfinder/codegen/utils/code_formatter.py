def line_continuation(block: str) -> str:
    lines = block.strip('\n').split('\n')
    lines_width = max(map(len, lines))
    return (
        "\n".join(line.ljust(lines_width) + " \\" for line in lines[:-1]) 
      + "\n" 
      + lines[-1] 
      + "\n"
    )
