"""TF-IDF text neighbors and a classical MDS map for a small indication catalog."""

from collections import Counter
import re

import numpy as np


STOP_WORDS = frozenset("a an and are as at be by for from in into is of on or the to was with".split())
WORD = re.compile(r"[a-z0-9]+")


def _terms(text):
    normalized = re.sub(r"'s\b", "", text.casefold().replace("’", "'"))
    words = [word for word in WORD.findall(normalized) if word not in STOP_WORDS]
    counts = Counter(words)
    counts.update(f"{first} {second}" for first, second in zip(words, words[1:]))
    return counts


def _cosine_similarity(documents):
    counts = [_terms(text) for text in documents]
    terms = sorted({term for document in counts for term in document})
    vocabulary = {term: index for index, term in enumerate(terms)}
    weights = np.zeros((len(documents), len(vocabulary)))
    for row, document in enumerate(counts):
        for term, count in document.items():
            weights[row, vocabulary[term]] = 1 + np.log(count)

    document_frequency = np.count_nonzero(weights, axis=0)
    weights *= 1 + np.log((1 + len(documents)) / (1 + document_frequency))
    lengths = np.linalg.norm(weights, axis=1, keepdims=True)
    weights /= np.where(lengths > 0, lengths, 1)
    return np.clip(weights @ weights.T, 0, 1)


def _mds(similarity):
    # For L2-normalized document vectors, squared Euclidean distance is
    # twice the cosine distance. The diagonal is zero even for empty documents.
    squared_distances = 2 * (1 - similarity)
    np.fill_diagonal(squared_distances, 0)
    mean = squared_distances.mean(axis=0)
    centered = -0.5 * (squared_distances - mean[:, None] - mean + mean.mean())
    eigenvalues, eigenvectors = np.linalg.eigh(centered)
    usable = np.flatnonzero(eigenvalues > 1e-12)[::-1]
    coordinates = np.zeros((len(similarity), 2))

    # An equal-eigenvalue subspace has no preferred rotation. Project fixed
    # probes onto it so its plotted axes do not depend on LAPACK's basis choice.
    probes = np.random.default_rng(0).standard_normal(coordinates.shape)
    axis = 0
    while axis < coordinates.shape[1] and usable.size:
        value = eigenvalues[usable[0]]
        tied = np.isclose(eigenvalues[usable], value, rtol=1e-9, atol=1e-12)
        basis = eigenvectors[:, usable[tied]]
        width = min(basis.shape[1], coordinates.shape[1] - axis)
        if basis.shape[1] > 1:
            projected = basis @ (basis.T @ probes[:, axis:axis + width])
            if np.linalg.matrix_rank(projected) == width:
                basis, _ = np.linalg.qr(projected)
        for vector in basis[:, :width].T:
            pivot = np.argmax(np.abs(vector))
            coordinates[:, axis] = vector * np.copysign(np.sqrt(value), vector[pivot])
            axis += 1
        usable = usable[~tied]
    return coordinates


def _spread_coincident_points(coordinates):
    groups = {}
    for index, point in enumerate(coordinates):
        groups.setdefault(tuple(point.round(10)), []).append(index)
    for cluster in groups.values():
        if len(cluster) <= 1:
            continue
        angles = np.linspace(0, 2 * np.pi, num=len(cluster), endpoint=False)
        coordinates[cluster] += 0.025 * np.column_stack((np.cos(angles), np.sin(angles)))


def embed_indications(rows):
    """Map unique IDs to x/y coordinates and ranked (neighbor ID, cosine) pairs.

    Each row supplies an ID and English indication text. The same full catalog
    yields the same layout regardless of input order. Coincident points are
    slightly separated for display after computing text similarity.
    """
    records = sorted(rows, key=lambda row: repr(row["id"]))
    if not records:
        return {}
    identifiers = [row["id"] for row in records]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Indication IDs must be unique.")

    similarity = _cosine_similarity([row["text"] for row in records]).round(14)
    coordinates = _mds(similarity)
    _spread_coincident_points(coordinates)

    result = {}
    for index, identifier in enumerate(identifiers):
        neighbors = sorted(
            ((other, float(score)) for other, score in enumerate(similarity[index]) if other != index),
            key=lambda neighbor: (-neighbor[1], neighbor[0]),
        )
        result[identifier] = {
            "x": float(coordinates[index, 0]),
            "y": float(coordinates[index, 1]),
            "neighbors": [(identifiers[other], score) for other, score in neighbors],
        }
    return result
