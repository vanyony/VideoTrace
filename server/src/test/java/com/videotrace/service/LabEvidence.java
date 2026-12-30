package com.videotrace.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.videotrace.dto.TranscriptSegment;
import com.videotrace.dto.VideoContext;
import java.nio.file.*;
import java.util.*;

/** Local experiment adapter. No server, remote media URLs or credentials. */
public final class LabEvidence {
    public static void main(String[] args) throws Exception {
        var json = new ObjectMapper();
        var input = json.readTree(System.in);
        if (input.has("file")) {
            var file = Path.of(input.required("file").asText()).toRealPath();
            var times = json.treeToValue(input.required("times"), long[].class);
            if (!Files.isRegularFile(file) || times.length < 1 || times.length > 12)
                throw new IllegalArgumentException("Expected a local file and 1–12 timestamps");
            var frames = new VideoFrameService(new ExternalCallLimiter(null,1,1,1,1,1,1,1));
            var result = new ArrayList<Map<String,Object>>();
            for (long t : times) {
                if (t < 0) throw new IllegalArgumentException("Negative timestamp");
                result.add(frames.extract(file.toString(), t));
            }
            json.writeValue(System.out, result);
            return;
        }
        List<VideoContext.VideoSegment> segments;
        if (input.has("segments")) {
            segments = Arrays.asList(json.treeToValue(input.required("segments"), VideoContext.VideoSegment[].class));
        } else {
            var cues = json.treeToValue(input.required("cues"), TranscriptSegment[].class);
            segments = VideoContextService.merge(Arrays.asList(cues), List.of());
        }
        var documents = segments.stream().map(s -> s.transcript()+" "+String.join(" ",s.ocrTexts())).toList();
        var scores = new LinkedHashMap<String,double[]>();
        for (var q : input.required("queries"))
            scores.put(q.asText(), Bm25Ranking.scores(q.asText(), documents));
        json.writeValue(System.out, Map.of("segments", segments, "scores", scores));
    }
}
