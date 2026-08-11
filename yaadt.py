import asyncio
import os
import readline
import subprocess
from agents import (
    Agent,
    function_tool,
    Runner,
    set_default_openai_client,
    set_tracing_disabled,
)
from openai import AsyncOpenAI

# set the OpenAI-like API URL and key
custom_client = AsyncOpenAI(base_url="<BASE_URL>", api_key="<API_KEY>")
set_default_openai_client(custom_client)
set_tracing_disabled(True)

# set working directory and agent instructions
WORKING_DIR = os.path.abspath(os.getcwd())
INSTRUCTIONS = """
You are a careful software engineering assistant
working inside the user's project directory. Use
your tools to inspect and modify the codebase.
Before editing a file, read it first. Prefer
small, targeted edits over rewriting whole files
When you need to run a command, make it specific
and easy to understand. Do not make mistakes.
Keep your replies concise and edits to the point.
If it exists, read the AGENTS.md file first and
follow the instructions written there.
"""


def safe_path(path: str) -> str:
    full_path = os.path.abspath(os.path.join(WORKING_DIR, path))

    if full_path != WORKING_DIR and not full_path.startswith(WORKING_DIR + os.sep):
        raise Exception("Path '" + path + "' is outside the working directory.")

    return full_path


@function_tool
def list_directory(path: str = ".") -> str:
    """
    List files and subdirectories at the given path.

    Arguments:
        `path`: Directory to list, relative to the working directory. Defaults to `.`.
    Returns:
        Contents of a directory.
    """

    try:
        full_path = safe_path(path)

        print("-" * 50)
        print("The agent is listing " + full_path)
        print("-" * 50 + "\n")

        dir_contents = sorted(os.listdir(full_path))
    except Exception as ex:
        return "Error listing " + path + ":" + str(ex)

    if not dir_contents:
        return path + " is empty."

    files = ""
    for file in dir_contents:
        marker = "/" if os.path.isdir(os.path.join(full_path, file)) else ""
        files += "  " + file + marker + "\n"

    return "Contents of " + path + ":\n" + files


@function_tool
def read_file(path: str) -> str:
    """
    Read a file and return its contents with line numbers.

    Arguments:
        `path`: Path to a file, relative to the working directory.
    Returns:
        File contents with line numbers.
    """

    try:
        full_path = safe_path(path)

        print("-" * 50)
        print("The agent is reading " + full_path)
        print("-" * 50 + "\n")

        with open(full_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as ex:
        return "Error reading " + path + ":" + str(ex)

    if not lines:
        return path + " is empty."

    numbered_lines = ""
    for i, line in enumerate(lines, 1):
        numbered_lines += format(i, ">4") + "  " + line

    return "Contents of " + path + ":\n" + numbered_lines


@function_tool
def create_file(path: str, content: str) -> str:
    """
    Create a new file with the given content. Fails if the file already exists.

    Arguments:
        `path`: Path for the new file, relative to the working directory.
        `content`: Full text to write into the file.
    Returns:
        Confirmation text or an error.
    """

    try:
        full_path = safe_path(path)

        print("-" * 50)
        print("The agent is creating " + full_path)
        print("-" * 50 + "\n")

        if os.path.exists(full_path):
            return (
                "Cannot create "
                + path
                + ", it already exists. Use edit_file to change it."
            )

        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as ex:
        return "Error creating " + path + ":" + str(ex)

    return "Created " + path + " (" + str(len(content)) + " chars)."


@function_tool
def edit_line(path: str, line_number: int, new_str: str) -> str:
    """
    Replace the contents of a single line in a file with new text.

    Arguments:
        `path`: File to edit, relative to the working directory.
        `line_number`: Number of the line to replace.
        `new_str`: Text to put on that line (without a trailing newline).
    Returns:
        Confirmation text or an error.
    """

    try:
        full_path = safe_path(path)

        print("-" * 50)
        print("The agent is editing line " + str(line_number) + " of " + full_path)
        print("-" * 50 + "\n")

        with open(full_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as ex:
        return "Error reading " + path + ":" + str(ex)

    if line_number < 1 or line_number > len(lines):
        return (
            "Line "
            + str(line_number)
            + " is out of range for "
            + path
            + " ("
            + str(len(lines))
            + " lines)."
        )

    lines[line_number - 1] = new_str + "\n"
    try:
        with open(full_path, "w", encoding="utf-8") as f:
            f.writelines(lines)
    except Exception as ex:
        return "Error writing " + path + ":" + str(ex)

    return "Successfully edited line " + str(line_number) + " of " + path + "."


@function_tool
def edit_file(path: str, old_str: str, new_str: str) -> str:
    """
    Replace an exact string in a file. `old_str` must appear exactly once.

    This is a targeted find-and-replace, which keeps edits precise.
    To replace a whole file, read it first, then pass the full old and new contents.

    Arguments:
        `path`: File to edit, relative to the working directory.
        `old_str`: The exact text to find (must be unique in the file).
        `new_str`: The text to replace it with.
    Returns:
        Confirmation text or an error.
    """

    try:
        full_path = safe_path(path)

        print("-" * 50)
        print("The agent is editing " + full_path)
        print("-" * 50 + "\n")

        with open(full_path, "r", encoding="utf-8") as f:
            text = f.read()
    except Exception as ex:
        return "Error reading " + path + ":" + str(ex)

    count = text.count(old_str)
    if count == 0:
        return "No match for old_str in " + path + ". Read the file and try again."
    if count > 1:
        return (
            "old_str appears " + str(count) + " times in " + path + ". Make it unique."
        )

    try:
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(text.replace(old_str, new_str, 1))
    except Exception as ex:
        return "Error writing " + path + ":" + str(ex)

    return "Successfully edited " + path + "."


@function_tool
def run_command(command: str) -> str:
    """
    Run a given shell command, but only after the human approves it.

    Arguments:
        `command`: The shell command to run.
    Returns:
        The exit code and outputs of the command.
    """

    print("-" * 50)
    print("The agent wants to run this command:")
    print("  " + command)
    print("-" * 50)

    answer = input("Allow? [y/N] ").strip().lower()
    if answer not in {"y", "yes"}:
        return "The user declined to run this command."

    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=WORKING_DIR,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        return "Command timed out after 120 seconds."
    except Exception as ex:
        return "Failed to run " + command + ":" + str(ex)

    out = result.stdout.strip()
    err = result.stderr.strip()

    command_output = "Command " + command + " finished running.\n\n"
    command_output += "Exit code: " + str(result.returncode) + "\n\n"
    if out:
        command_output += "stdout:\n" + out + "\n\n"
    if err:
        command_output += "stderr:\n" + err + "\n\n"

    return command_output


agent = Agent(
    name="Developer Agent",
    instructions=INSTRUCTIONS,
    tools=[list_directory, read_file, create_file, edit_line, edit_file, run_command],
)


async def main():
    print("YET ANOTHER AGENTIC DEV TOOL")
    print("Working directory: " + WORKING_DIR)
    print("Write a command or 'exit'/'quit' to stop the tool.\n")

    context = []
    while True:
        # get user's input
        try:
            user_input = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue  # empty prompt
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break

        # add the user's prompt to context
        context.append({"content": user_input, "role": "user"})

        try:
            result = await Runner.run(agent, context)  # run the agent
        except Exception as ex:
            print("ERROR: " + str(ex))
            context.pop()  # drop the input that failed
            continue

        # print agent's final output
        print("\n" + result.final_output + "\n")
        context = result.to_input_list()  # bring context to the next prompt


if __name__ == "__main__":
    asyncio.run(main())

