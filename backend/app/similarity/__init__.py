"""Compares the projects of one hackathon with each other. Only plain Python: no AI and no outside service.

    fingerprints    numbers for short runs of words or code, and equal runs in two texts
    code            source code as a list of tokens, without comments, imports and layout
    projects        what is compared of every project, and what is not counted (starter project, common text)
    report          all projects of a hackathon: the most similar pairs, coverage and limits
    pair            two projects side by side: equal passages, equal code, equal files
    records         the starter project, and what a person noted about a pair

A high number is a reason to look, never a proof. Nothing here changes a score or a decision.
docs/PLAGIARISM_DETECTION.md explains the method.
"""
