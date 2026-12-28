"""Turns everything that a team handed in into one readable text for both evaluators: submission.md.

    collect     every file with a status and a reason, and the text of the readable ones
    facts       what the files say about the project: parts, folders, entry points, addresses of the API
    markdown    the structured text
    build       puts the steps together, removes secrets and identities, and stays inside the size limit

The same files always give the same text. No AI is used here, and nothing of a project is ever executed.
docs/SUBMISSION_PROCESSING.md explains the steps.
"""
