#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define MAX_FILE_SIZE 65536
#define MAX_CUES 12
#define MAX_LABELS 24
#define MAX_LABEL_TEXT 320
#define SECRET_SLOT_SIZE 256

typedef struct {
    uint32_t id;
    uint32_t position;
    uint32_t sample_offset;
    uint16_t label_len;
    char *label;
} CuePoint;

typedef struct {
    uint32_t cue_id;
    uint16_t text_len;
    char *text;
} LabelEntry;

static CuePoint cues[MAX_CUES];
static LabelEntry label_log[MAX_LABELS];
static size_t cue_count = 0;
static size_t label_count = 0;
static int fmt_ok = 0;
static int data_seen = 0;
static int score_ok = 0;
static uint32_t score_key = 0;
static uint32_t history_key = 0x48495354u;
static char *secret_slot = NULL;

static uint16_t rd16(const unsigned char *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t rd32(const unsigned char *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint32_t rotl32(uint32_t x, unsigned int n) {
    return (x << n) | (x >> (32U - n));
}

static void die(const char *msg) {
    puts(msg);
    exit(1);
}

static void banner(void) {
    puts("Heap Karaoke 2AM");
    puts("send decimal length, newline, then the WAV bytes");
    printf("length> ");
    fflush(stdout);
}

static int read_exact(unsigned char *buf, size_t len) {
    size_t got = 0;
    while (got < len) {
        ssize_t n = read(STDIN_FILENO, buf + got, len - got);
        if (n <= 0) {
            return 0;
        }
        got += (size_t)n;
    }
    return 1;
}

static CuePoint *find_cue(uint32_t id) {
    for (size_t i = 0; i < cue_count; i++) {
        if (cues[i].id == id) {
            return &cues[i];
        }
    }
    return NULL;
}

static int valid_label_text(const unsigned char *text, size_t len) {
    if (len < 8 || len > MAX_LABEL_TEXT) {
        return 0;
    }
    if (len < 4 || memcmp(text, "LYR:", 4) != 0) {
        return 0;
    }

    int has_space = 0;
    for (size_t i = 0; i < len; i++) {
        if (text[i] == '\0') {
            return 0;
        }
        if (!isprint((unsigned char)text[i])) {
            return 0;
        }
        if (text[i] == ' ') {
            has_space = 1;
        }
    }
    return has_space;
}

static void add_cue(uint32_t id, uint32_t position, uint32_t sample_offset) {
    if (cue_count >= MAX_CUES) {
        die("too many cue points");
    }
    if (id == 0 || find_cue(id) != NULL) {
        die("bad cue point");
    }
    cues[cue_count].id = id;
    cues[cue_count].position = position;
    cues[cue_count].sample_offset = sample_offset;
    cues[cue_count].label_len = 0;
    cues[cue_count].label = NULL;
    cue_count++;
}

static void add_label(uint32_t cue_id, const unsigned char *text, size_t text_len) {
    CuePoint *cue = find_cue(cue_id);
    if (!cue) {
        die("orphan label");
    }
    if (label_count >= MAX_LABELS) {
        die("too many labels");
    }
    if (!valid_label_text(text, text_len)) {
        die("bad label text");
    }

    if (cue->label != NULL) {
        // The active owner releases its allocation. label_log intentionally
        // retains the old address, creating the historical dangling pointer.
        free(cue->label);
    }

    char *copy = malloc(text_len + 1);
    if (!copy) {
        exit(1);
    }
    memcpy(copy, text, text_len);
    copy[text_len] = '\0';

    label_log[label_count].cue_id = cue_id;
    label_log[label_count].text_len = (uint16_t)text_len;
    label_log[label_count].text = copy;

    history_key ^= cue_id ^ ((uint32_t)text_len << 16) ^ (uint32_t)(label_count + 1);
    for (size_t i = 0; i < text_len; i++) {
        history_key ^= (uint32_t)text[i] + ((uint32_t)(i & 0xffU) << 8);
        history_key = rotl32(history_key, 9) * 0x7feb352du + 0x846ca68bu;
    }
    label_count++;

    cue->label = copy;
    cue->label_len = (uint16_t)text_len;
}

static void parse_fmt(const unsigned char *data, uint32_t len) {
    if (fmt_ok) {
        die("duplicate fmt");
    }
    if (len < 16) {
        die("fmt chunk too short");
    }

    uint16_t audio_format = rd16(data);
    uint16_t channels = rd16(data + 2);
    uint32_t sample_rate = rd32(data + 4);
    uint32_t byte_rate = rd32(data + 8);
    uint16_t block_align = rd16(data + 12);
    uint16_t bits = rd16(data + 14);

    if (audio_format != 1 || channels != 1 || sample_rate != 8000 || byte_rate != 8000 || block_align != 1 || bits != 8) {
        die("unsupported audio format");
    }
    fmt_ok = 1;
}

static void parse_cue(const unsigned char *data, uint32_t len) {
    if (cue_count != 0) {
        die("duplicate cue chunk");
    }
    if (len < 4) {
        die("cue chunk too short");
    }

    uint32_t count = rd32(data);
    if (count == 0 || count > MAX_CUES || len != 4U + count * 24U) {
        die("bad cue table");
    }

    uint32_t last_offset = 0;
    size_t off = 4;
    for (uint32_t i = 0; i < count; i++) {
        uint32_t id = rd32(data + off);
        uint32_t position = rd32(data + off + 4);
        const unsigned char *chunk_id = data + off + 8;
        uint32_t chunk_start = rd32(data + off + 12);
        uint32_t block_start = rd32(data + off + 16);
        uint32_t sample_offset = rd32(data + off + 20);
        off += 24;

        if (memcmp(chunk_id, "data", 4) != 0 || chunk_start != 0 || block_start != 0 || position != sample_offset) {
            die("bad cue point");
        }
        if (i != 0 && sample_offset <= last_offset) {
            die("cue points out of order");
        }
        last_offset = sample_offset;
        add_cue(id, position, sample_offset);
    }
}

static void parse_labl(const unsigned char *data, uint32_t len) {
    if (len < 6) {
        die("label too short");
    }

    uint32_t cue_id = rd32(data);
    const unsigned char *text = data + 4;
    size_t text_len = (size_t)len - 4;
    if (text_len > 0 && text[text_len - 1] == '\0') {
        text_len--;
    }
    add_label(cue_id, text, text_len);
}

static void parse_list(const unsigned char *data, uint32_t len) {
    if (len < 4) {
        die("LIST chunk too short");
    }
    if (memcmp(data, "adtl", 4) != 0) {
        return;
    }

    size_t off = 4;
    while (off + 8 <= len) {
        const unsigned char *sub_id = data + off;
        uint32_t sub_len = rd32(data + off + 4);
        off += 8;
        if (off + sub_len > len) {
            die("LIST subchunk escaped");
        }
        if (memcmp(sub_id, "labl", 4) == 0) {
            parse_labl(data + off, sub_len);
        }
        off += (size_t)sub_len + (sub_len & 1U);
    }
    if (off != len) {
        die("LIST padding mismatch");
    }
}

static int count_zero_crossings(const unsigned char *data, uint32_t len) {
    int crossings = 0;
    int prev = (int)data[0] - 128;
    for (uint32_t i = 1; i < len; i++) {
        int cur = (int)data[i] - 128;
        if ((prev < 0 && cur >= 0) || (prev >= 0 && cur < 0)) {
            crossings++;
        }
        prev = cur;
    }
    return crossings;
}

static int cue_points_on_beats(const unsigned char *data, uint32_t len) {
    if (cue_count < 2) {
        return 0;
    }
    for (size_t i = 0; i < cue_count; i++) {
        CuePoint *cue = &cues[i];
        uint32_t p = cue->sample_offset;
        if (p == 0 || p + 1 >= len || (p & 15U) != 0 || cue->label == NULL) {
            return 0;
        }
        if (data[p] != 128) {
            return 0;
        }
        int before = (int)data[p - 1] - 128;
        int after = (int)data[p + 1] - 128;
        if (!((before > 0 && after < 0) || (before < 0 && after > 0))) {
            return 0;
        }
    }
    return 1;
}

static uint32_t score_fingerprint(const unsigned char *data, uint32_t len, int avg_amp, int crossings) {
    uint32_t h = 0x32414d4au ^ len;
    for (uint32_t i = 0; i < len; i++) {
        h ^= (uint32_t)data[i] + ((i & 0xffU) << 8);
        h = rotl32(h, 5) * 0x45d9f3bu + 0x27100001u;
    }
    h ^= (uint32_t)avg_amp * 0x00010001u;
    h ^= (uint32_t)crossings * 0x9e3779b1u;
    h ^= (uint32_t)cue_count * 0x51ed270bu;
    return h;
}

static void unlock_secret(void) {
    if (secret_slot != NULL) {
        return;
    }

    const char *flag = getenv("FLAG");
    if (flag == NULL || flag[0] == '\0') {
        die("FLAG is not configured");
    }
    if (strlen(flag) >= SECRET_SLOT_SIZE) {
        die("FLAG is too long");
    }

    secret_slot = malloc(SECRET_SLOT_SIZE);
    if (!secret_slot) {
        exit(1);
    }
    memcpy(secret_slot, flag, strlen(flag) + 1);
}

static void parse_data(const unsigned char *data, uint32_t len) {
    if (!fmt_ok) {
        die("data arrived before fmt");
    }
    if (data_seen) {
        die("duplicate data chunk");
    }
    data_seen = 1;

    if (len < 512 || len > 2048 || (len & 63U) != 0) {
        die("track length outside midnight rules");
    }
    if (data[0] != 128 || data[len - 1] != 128) {
        die("track must start and end at silence");
    }

    long amp_sum = 0;
    int window_ok = 1;
    for (uint32_t i = 0; i < len; i++) {
        int centered = (int)data[i] - 128;
        amp_sum += centered < 0 ? -centered : centered;
    }
    for (uint32_t base = 0; base < len; base += 64) {
        unsigned char lo = 255;
        unsigned char hi = 0;
        long local = 0;
        for (uint32_t j = 0; j < 64; j++) {
            unsigned char s = data[base + j];
            if (s < lo) {
                lo = s;
            }
            if (s > hi) {
                hi = s;
            }
            int centered = (int)s - 128;
            local += centered < 0 ? -centered : centered;
        }
        int local_avg = (int)(local / 64);
        if (lo > 104 || hi < 152 || local_avg < 24 || local_avg > 56) {
            window_ok = 0;
        }
    }

    int avg_amp = (int)(amp_sum / (long)len);
    int crossings = count_zero_crossings(data, len);
    int cues_ok = cue_points_on_beats(data, len);

    if (avg_amp >= 28 && avg_amp <= 56 && crossings >= 48 && crossings <= 180 && window_ok && cues_ok) {
        score_ok = 1;
        score_key = score_fingerprint(data, len, avg_amp, crossings);
        unlock_secret();
    } else {
        printf("score rejected: avg_amp=%d zero_crossings=%d windows=%s cues=%s\n",
               avg_amp,
               crossings,
               window_ok ? "ok" : "bad",
               cues_ok ? "ok" : "bad");
    }
}

static uint32_t label_hash(const CuePoint *cue) {
    uint32_t h = 0x6c61626cu ^ cue->id;
    if (!cue->label) {
        return h;
    }
    for (uint16_t i = 0; i < cue->label_len; i++) {
        h ^= (unsigned char)cue->label[i];
        h = rotl32(h, 7) + 0x165667b1u;
    }
    return h;
}

static uint32_t encore_mask(void) {
    return rotl32(score_key, 3) ^ 0x414d324bu;
}

static uint32_t encore_guard(const CuePoint *cue) {
    uint32_t h = score_key ^ cue->id ^ ((uint32_t)label_count * 0x1f123bb5u);
    h ^= label_hash(cue);
    return rotl32(h, 11) + 0x2a6d6f6fu;
}

static uint32_t history_guard(void) {
    return rotl32(history_key ^ score_key ^ 0x5345544cu, 5) + 0x2f6b6f21u;
}

static void show_encore(uint32_t id) {
    if (!score_ok) {
        puts("no encore without a passing score");
        return;
    }

    for (size_t i = 0; i < label_count; i++) {
        if (label_log[i].cue_id == id) {
            printf("encore cue %u: %s\n", id, label_log[i].text);
            return;
        }
    }
    puts("encore cue missing");
}

static void parse_enco(const unsigned char *data, uint32_t len) {
    if (len != 12) {
        die("bad encore chunk");
    }
    if (!score_ok) {
        puts("no encore without a passing score");
        return;
    }

    uint32_t cue_id = rd32(data) ^ encore_mask();
    CuePoint *cue = find_cue(cue_id);
    if (!cue) {
        puts("encore cue missing");
        return;
    }
    if (rd32(data + 4) != encore_guard(cue)) {
        puts("encore off-key");
        return;
    }
    if (rd32(data + 8) != history_guard()) {
        puts("encore setlist mismatch");
        return;
    }
    show_encore(cue_id);
}

static void parse_file(const unsigned char *buf, size_t len) {
    if (len < 12 || memcmp(buf, "RIFF", 4) != 0 || memcmp(buf + 8, "WAVE", 4) != 0) {
        die("not a WAV file");
    }

    uint32_t riff_len = rd32(buf + 4);
    if ((size_t)riff_len + 8U != len) {
        die("RIFF length mismatch");
    }

    size_t off = 12;
    while (off + 8 <= len) {
        const unsigned char *chunk_id = buf + off;
        uint32_t chunk_len = rd32(buf + off + 4);
        off += 8;
        if (off + chunk_len > len) {
            die("chunk escaped file");
        }

        const unsigned char *chunk = buf + off;
        if (memcmp(chunk_id, "fmt ", 4) == 0) {
            parse_fmt(chunk, chunk_len);
        } else if (memcmp(chunk_id, "cue ", 4) == 0) {
            parse_cue(chunk, chunk_len);
        } else if (memcmp(chunk_id, "LIST", 4) == 0) {
            parse_list(chunk, chunk_len);
        } else if (memcmp(chunk_id, "data", 4) == 0) {
            parse_data(chunk, chunk_len);
        } else if (memcmp(chunk_id, "enco", 4) == 0) {
            parse_enco(chunk, chunk_len);
        }
        off += (size_t)chunk_len + (chunk_len & 1U);
    }

    if (!score_ok) {
        puts("track processed, but no midnight score");
    }
}

int main(void) {
    setvbuf(stdin, NULL, _IONBF, 0);
    setvbuf(stdout, NULL, _IONBF, 0);
    setvbuf(stderr, NULL, _IONBF, 0);

    banner();

    char line[32];
    if (!fgets(line, sizeof(line), stdin)) {
        return 1;
    }

    unsigned long length = strtoul(line, NULL, 10);
    if (length == 0 || length > MAX_FILE_SIZE) {
        puts("invalid length");
        return 1;
    }

    unsigned char *buf = malloc(length);
    if (!buf) {
        return 1;
    }
    if (!read_exact(buf, length)) {
        puts("short read");
        free(buf);
        return 1;
    }

    parse_file(buf, length);
    free(buf);
    return 0;
}
