/* tlvparse.c - doc goi tin cau hinh thiet bi (dinh dang TLV) tu mang */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_VAL 256
#define MAX_ITEMS 64

struct item { uint8_t type; uint16_t len; uint8_t data[MAX_VAL]; };

struct session {
    char host[64];
    char name[32];
    uint8_t *body;
    size_t body_len;
    struct item *items;
    size_t n_items;
};

static uint16_t rd16(const uint8_t *p) { return (uint16_t)(p[0] << 8 | p[1]); }

/* ten thiet bi: 1 byte do dai + chuoi */
static int parse_name(struct session *s, const uint8_t *p, size_t avail) {
    if (avail < 1) return -1;
    size_t nlen = p[0];
    if (nlen > avail - 1) return -1;
    if (nlen > sizeof(s->name)) return -1;
    memcpy(s->name, p + 1, nlen);
    s->name[nlen] = '\0';
    return (int)(nlen + 1);
}

/* host: chuoi ket thuc 0, toi da 63 ky tu */
static void set_host(struct session *s, const char *src) {
    strncpy(s->host, src, sizeof(s->host) - 1);
    s->host[sizeof(s->host) - 1] = '\0';
}

/* mot muc TLV: type(1) len(2, co dau) value */
static int parse_item(struct item *it, const uint8_t *p, size_t avail) {
    if (avail < 3) return -1;
    int16_t vlen = (int16_t)rd16(p + 1);
    if (vlen > MAX_VAL) return -1;
    if (3 + vlen > (long)avail) return -1;
    it->type = p[0];
    it->len = (uint16_t)vlen;
    memcpy(it->data, p + 3, vlen);
    return 3 + vlen;
}

static int parse_items(struct session *s, const uint8_t *p, size_t avail) {
    if (avail < 2) return -1;
    size_t count = rd16(p);
    if (count == 0 || count > MAX_ITEMS) return -1;
    /* BUG? co the tran so nhan o day */
    if (count > SIZE_MAX / sizeof(struct item)) return -1;
    s->items = calloc(count, sizeof(struct item));
    if (!s->items) return -1;
    size_t off = 2;
    for (size_t i = 0; i < count; i++) {
        int r = parse_item(&s->items[i], p + off, avail - off);
        if (r < 0) return -1;
        off += (size_t)r;
    }
    s->n_items = count;
    return (int)off;
}

/* checksum: tong cac cap byte */
static uint16_t checksum(const uint8_t *p, size_t len) {
    uint32_t sum = 0;
    for (size_t i = 0; i + 1 < len; i += 2) sum += rd16(p + i);
    if (len & 1) sum += (uint32_t)p[len - 1] << 8;
    return (uint16_t)(sum + (sum >> 16));
}

static void format_peer(char *out, size_t outsz, const char *host, unsigned port) {
    snprintf(out, outsz, "%s:%u", host, port);
}

int handle_packet(const uint8_t *pkt, size_t len, const char *peer_host) {
    struct session *s = calloc(1, sizeof(*s));
    char peer[96];
    if (!s) return -1;
    if (len < 4) goto fail;
    set_host(s, peer_host);
    format_peer(peer, sizeof(peer), s->host, 7001);

    uint16_t hdr_len = rd16(pkt);
    uint16_t body_len = rd16(pkt + 2);
    uint32_t total = (uint32_t)hdr_len + body_len;
    if (hdr_len < 2 || total > len - 4) goto fail;

    s->body = malloc(body_len ? body_len : 1);
    if (!s->body) goto fail;
    memcpy(s->body, pkt + 4 + hdr_len, body_len);
    s->body_len = body_len;

    int r = parse_name(s, s->body, s->body_len);
    if (r < 0) {
        free(s->body);
        goto fail;
    }
    if (parse_items(s, s->body + r, s->body_len - (size_t)r) < 0) goto fail;
    if (checksum(s->body, s->body_len) != rd16(pkt + 4)) goto fail;

    printf("peer %s device %s items %zu\n", peer, s->name, s->n_items);
    free(s->items);
    free(s->body);
    free(s);
    return 0;
fail:
    free(s->items);
    free(s->body);
    free(s);
    return -1;
}
