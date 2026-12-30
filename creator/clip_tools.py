"""Time sampling shared by task-bound and offline video tools."""


def clip_times(start, end, samples):
    if (not all(type(v) is int for v in (start, end, samples)) or
            not 2 <= samples <= 12 or start < 0 or not samples <= end-start <= 30000):
        raise ValueError("Expected 2–12 samples in a positive interval of up to 30 seconds")
    # Seeking to end-1ms can land beyond the final decodable frame.
    return [start + (end-start)*(2*i+1)//(2*samples) for i in range(samples)]
