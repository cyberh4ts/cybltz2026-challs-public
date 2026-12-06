#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PROFILE_ROOT "/opt/port-authority/profiles/"
#define HEADER "PORTAUTH-LABEL-v1"
#define PREVIEW_LEN 768

static void usage(const char *prog) {
    fprintf(stderr, "usage: %s <profile> <cargo> <destination> <output>\n", prog);
}

static void printable_preview(char *buf, size_t n) {
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)buf[i];
        if (c == '\0' || c < 0x20 || c > 0x7e) {
            buf[i] = '.';
        }
    }
}

static int hex_nibble(char ch) {
    if (ch >= '0' && ch <= '9') return ch - '0';
    if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
    if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
    return -1;
}

/* The cargo importer already resolved one alias layer. This native legacy
 * renderer resolves another one before opening a template. */
static int decode_alias(const char *source, char *target, size_t capacity) {
    size_t out = 0;
    for (size_t i = 0; source[i] != '\0'; i++) {
        unsigned char value = (unsigned char)source[i];
        if (source[i] == '%' && source[i + 1] != '\0' && source[i + 2] != '\0') {
            int high = hex_nibble(source[i + 1]);
            int low = hex_nibble(source[i + 2]);
            if (high >= 0 && low >= 0) {
                value = (unsigned char)((high << 4) | low);
                i += 2;
            }
        }
        if (value == '\0' || out + 1 >= capacity) return -1;
        target[out++] = (char)value;
    }
    target[out] = '\0';
    return 0;
}

int main(int argc, char **argv) {
    if (argc != 5) {
        usage(argv[0]);
        return 64;
    }

    const char *profile = argv[1];
    const char *cargo = argv[2];
    const char *destination = argv[3];
    const char *output_path = argv[4];

    char decoded_profile[512];
    if (decode_alias(profile, decoded_profile, sizeof(decoded_profile)) != 0) {
        fprintf(stderr, "renderer: invalid legacy profile alias\n");
        return 65;
    }

    char profile_path[512];
    int written = snprintf(profile_path, sizeof(profile_path), "%s%s", PROFILE_ROOT, decoded_profile);
    if (written < 0 || (size_t)written >= sizeof(profile_path)) {
        fprintf(stderr, "renderer: profile path too long\n");
        return 65;
    }

    /*
     * Historical renderer assumption: if the string begins with the trusted
     * root, it is inside the trusted root. The filesystem gets to interpret
     * dot segments later.
     */
    if (strncmp(profile_path, PROFILE_ROOT, strlen(PROFILE_ROOT)) != 0) {
        fprintf(stderr, "renderer: profile escaped trusted root\n");
        return 66;
    }

    FILE *profile_file = fopen(profile_path, "rb");
    if (profile_file == NULL) {
        fprintf(stderr, "renderer: could not open profile %s: %s\n", profile_path, strerror(errno));
        return 67;
    }

    char preview[PREVIEW_LEN + 1];
    size_t nread = fread(preview, 1, PREVIEW_LEN, profile_file);
    preview[nread] = '\0';
    fclose(profile_file);

    if (strncmp(preview, HEADER, strlen(HEADER)) != 0) {
        printable_preview(preview, nread);
        preview[nread] = '\0';
        fprintf(stderr, "renderer: template parse error in %s\n", profile_path);
        fprintf(stderr, "renderer: first bytes: %s\n", preview);
        return 67;
    }

    FILE *out = fopen(output_path, "wb");
    if (out == NULL) {
        fprintf(stderr, "renderer: could not write output %s: %s\n", output_path, strerror(errno));
        return 69;
    }

    fprintf(out, "PORT AUTHORITY CARGO LABEL\n");
    fprintf(out, "==========================\n");
    fprintf(out, "Cargo: %s\n", cargo);
    fprintf(out, "Destination: %s\n", destination);
    fprintf(out, "Profile: %s\n", decoded_profile);
    fprintf(out, "Status: READY FOR MANIFEST REVIEW\n");
    fclose(out);

    puts("renderer: label generated");
    return 0;
}
