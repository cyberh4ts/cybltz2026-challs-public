#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef struct Cue {
    void (*callback)(const char *label);
    char label[32];
} Cue;

static Cue *cues[8];
static Cue *selected;

static void normal_play(const char *label) {
    printf("playing cue: %s\n", label);
}

void encore(const char *label) {
    const char *flag = getenv("FLAG");
    (void)label;
    puts("Encore authorization accepted.");
    puts(flag && *flag ? flag : "FLAG is not configured");
}

static int hex_value(char value) {
    if (value >= '0' && value <= '9') return value - '0';
    if (value >= 'a' && value <= 'f') return value - 'a' + 10;
    if (value >= 'A' && value <= 'F') return value - 'A' + 10;
    return -1;
}

static int valid_hex_payload(const char *text, size_t count) {
    for (size_t index = 0; index < count * 2; index++) {
        if (!text[index] || hex_value(text[index]) < 0) return 0;
    }
    text += count * 2;
    if (*text == '\r') text++;
    if (*text == '\n') text++;
    return *text == '\0';
}

static int free_slot(void) {
    for (int index = 0; index < 8; index++) {
        if (!cues[index]) return index;
    }
    return -1;
}

int main(void) {
    char line[1024];
    setvbuf(stdin, NULL, _IONBF, 0);
    setvbuf(stdout, NULL, _IONBF, 0);
    alarm(120);
    puts("Mic Check rehearsal console");
    puts("Commands: NEW <label> | SELECT <id> | DROP <id> | LABEL <size> <hex> | PLAY | QUIT");

    while (fgets(line, sizeof(line), stdin)) {
        if (!strncmp(line, "NEW ", 4)) {
            int slot = free_slot();
            if (slot < 0) { puts("cue table full"); continue; }
            Cue *cue = malloc(sizeof(Cue));
            if (!cue) return 1;
            cue->callback = normal_play;
            size_t label_length = strcspn(line + 4, "\r\n");
            if (label_length >= sizeof(cue->label)) label_length = sizeof(cue->label) - 1;
            memcpy(cue->label, line + 4, label_length);
            cue->label[label_length] = 0;
            cues[slot] = cue;
            printf("cue id=%d\n", slot);
        } else if (!strncmp(line, "SELECT ", 7)) {
            int slot = atoi(line + 7);
            if (slot < 0 || slot >= 8 || !cues[slot]) { puts("missing cue"); continue; }
            selected = cues[slot];
            printf("selected=%d\n", slot);
        } else if (!strncmp(line, "DROP ", 5)) {
            int slot = atoi(line + 5);
            if (slot < 0 || slot >= 8 || !cues[slot]) { puts("missing cue"); continue; }
            free(cues[slot]);
            cues[slot] = NULL;
            puts("cue dropped");
        } else if (!strncmp(line, "LABEL ", 6)) {
            char *end = NULL;
            errno = 0;
            unsigned long requested = strtoul(line + 6, &end, 10);
            if (errno || !end || requested < 8 || requested > 256 || *end != ' ' ||
                !valid_hex_payload(end + 1, (size_t)requested)) {
                puts("bad label request");
                continue;
            }
            unsigned char *history = malloc((size_t)requested);
            if (!history) return 1;
            const char *hex = end + 1;
            for (size_t index = 0; index < (size_t)requested; index++) {
                history[index] = (unsigned char)((hex_value(hex[2 * index]) << 4) |
                                                  hex_value(hex[2 * index + 1]));
            }
            printf("historical label stored bytes=%lu\n", requested);
        } else if (!strncmp(line, "PLAY", 4)) {
            if (!selected) { puts("nothing selected"); continue; }
            selected->callback(selected->label);
        } else if (!strncmp(line, "QUIT", 4)) {
            break;
        } else {
            puts("unknown command");
        }
    }
    return 0;
}
