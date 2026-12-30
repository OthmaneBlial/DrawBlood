// Adapt libcompression's raw DEFLATE stream to Blood slices. No buffers cross calls.
#include <compression.h>
#include <stdlib.h>

compression_stream *db_inflate_open(void) {
    compression_stream *s = calloc(1, sizeof(*s));
    if (s && compression_stream_init(s, COMPRESSION_STREAM_DECODE, COMPRESSION_ZLIB) != COMPRESSION_STATUS_OK) {
        free(s);
        return NULL;
    }
    return s;
}

int db_inflate_read(compression_stream *s, const uint8_t *src, size_t len, uint8_t *dst,
                    size_t cap, size_t *used, size_t *written, uint32_t final) {
    s->src_ptr = src;
    s->src_size = len;
    s->dst_ptr = dst;
    s->dst_size = cap;
    int status = compression_stream_process(s, final ? COMPRESSION_STREAM_FINALIZE : 0);
    *used = len - s->src_size;
    *written = cap - s->dst_size;
    return status;
}

void db_inflate_close(compression_stream *s) {
    compression_stream_destroy(s);
    free(s);
}
