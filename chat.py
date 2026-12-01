"""A terminal assistant that can read files and run four local tools."""
import argparse
import json
import os
import shlex

from dotenv import load_dotenv
from groq import Groq
from tools.calculate import calculate
from tools.ls import ls
from tools.cat import cat
from tools.grep import grep
from pathlib import Path
import git
from tools.doctests import doctests
from tools.write_file import write_file
from tools.write_files import write_files
from tools.rm import rm

functions = {"calculate": calculate, "ls": ls, "cat": cat,"grep": grep, "doctests": doctests, "write_file": write_file,  "write_files": write_files, "rm": rm,}
tool_specs = [
    {'type': 'function', 'function': {
        'name': 'calculate', 'description': 'Evaluate an arithmetic expression.',
        'parameters': {'type': 'object', 'properties': {
            'expression': {'type': 'string'}}, 'required': ['expression']}}},
    {'type': 'function', 'function': {
        'name': 'ls', 'description': 'List a folder inside the working directory.',
        'parameters': {'type': 'object', 'properties': {'path': {'type': 'string'}}}}},
    {'type': 'function', 'function': {
        'name': 'cat', 'description': 'Read a UTF-8 text file.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
    {'type': 'function', 'function': {
        'name': 'grep', 'description': 'Find matching lines in files selected by a glob.',
        'parameters': {'type': 'object', 'properties': {
            'regex': {'type': 'string'}, 'path': {'type': 'string'}},
            'required': ['regex', 'path']}}},
]
text = {"type": "string"}

tool_specs.append({
    "type": "function",
    "function": {
        "name": "doctests",
        "description": "Run the doctests in a Python file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": text,
            },
            "required": ["path"],
        },
    },
})

tool_specs.append({
    "type": "function",
    "function": {
        "name": "write_file",
        "description": "Write one file and commit the change.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": text,
                "contents": text,
                "commit_message": text,
            },
            "required": ["path", "contents", "commit_message"],
        },
    },
})

tool_specs.append({
    "type": "function",
    "function": {
        "name": "write_files",
        "description": "Write several files in one commit.",
        "parameters": {
            "type": "object",
            "properties": {
                "files": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "path": text,
                            "contents": text,
                        },
                        "required": ["path", "contents"],
                    },
                },
                "commit_message": text,
            },
            "required": ["files", "commit_message"],
        },
    },
})

tool_specs.append({
    "type": "function",
    "function": {
        "name": "rm",
        "description": "Delete files matching a path or glob.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": text,
            },
            "required": ["path"],
        },
    },
})

class Chat:
    """Keep the history, including tool requests and results.

    >>> Chat().messages
    []
    >>> from unittest.mock import MagicMock, patch
    >>> reply = MagicMock(content='Ready', tool_calls=None)
    >>> reply.model_dump.return_value = {'role': 'assistant', 'content': 'Ready'}
    >>> client = MagicMock()
    >>> client.chat.completions.create.return_value.choices = [MagicMock(message=reply)]
    >>> conversation = Chat()
    >>> with patch(__name__ + '.Groq', return_value=client):
    ...     conversation.send_message('Hello')
    'Ready'
    >>> conversation.messages
    [{'role': 'user', 'content': 'Hello'}, {'role': 'assistant', 'content': 'Ready'}]
    """

    def __init__(self):
        """Start an empty conversation; see the class example."""
        self.messages = []
        try:
            repo = git.Repo(".")
            self.at_root = (
                repo.working_tree_dir is not None
                and Path(repo.working_tree_dir).resolve() == Path.cwd().resolve()
            )
        except git.exc.InvalidGitRepositoryError:
            self.at_root = False

        if self.at_root and Path("AGENTS.md").is_file():
            self.messages.append({
                "role": "system",
                "content": cat("AGENTS.md"),
            })

    def send_message(self, text):
        """Run tool requests until the model answers; see the class example."""
        load_dotenv()
        client = Groq()
        self.messages.append({'role': 'user', 'content': text})
        while True:
            completion = client.chat.completions.create(
                model=os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b'),
                messages=self.messages, tools=tool_specs,
            )
            message = completion.choices[0].message
            self.messages.append(message.model_dump(exclude_none=True))
            if not message.tool_calls:
                return message.content
            for call in message.tool_calls:
                try:
                    name = call.function.name
                    arguments = json.loads(call.function.arguments)
                    result = functions[name](**arguments)
                except (KeyError, ValueError, TypeError, OSError, git.exc.GitError) as error:
                    result = f'Tool error: {error}'
                self.messages.append({
                    'role': 'tool', 'tool_call_id': call.id, 'content': str(result),
                })


def repl():
    """Run manual commands without an API key, or send questions to the model.

    >>> from unittest.mock import patch
    >>> with patch('builtins.input', side_effect=['/calculate "6 * 7"', EOFError]):
    ...     repl()
    42
    >>> with patch('builtins.input', side_effect=KeyboardInterrupt):
    ...     repl()
    """
    chat = Chat()
    try:
        while True:
            text = input('chat> ')
            if text.startswith('/'):
                name, *arguments = shlex.split(text[1:])
                try:
                    if name == "write_files" and arguments:
                        arguments[0] = json.loads(arguments[0])
                    result = functions[name](*arguments)
                except (KeyError, ValueError, TypeError, OSError) as error:
                    result = f'Tool error: {error}'
                print(result)
                chat.messages.append({'role': 'user', 'content': text})
                chat.messages.append({'role': 'assistant', 'content': str(result)})
            else:
                print(chat.send_message(text))
    except (EOFError, KeyboardInterrupt):
        return


def main():
    """Support one question on the command line or an interactive session.

    >>> import sys
    >>> from unittest.mock import patch
    >>> with patch.object(sys, 'argv', ['chat']), patch(__name__ + '.repl') as loop:
    ...     main()
    ...     loop.assert_called_once()
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('message', nargs='?')
    args = parser.parse_args()

    try:
        repo = git.Repo(".")
        root = repo.working_tree_dir
    except git.exc.InvalidGitRepositoryError:
        root = None

    if root is None or Path(root).resolve() != Path.cwd().resolve():
        print("Error: start chat at the root of a Git repository.")
        return

    if args.message:
        print(Chat().send_message(args.message))
    else:
        repl()


if __name__ == '__main__':
    main()
