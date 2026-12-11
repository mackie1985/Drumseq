"""Minimal SoundFont 2/3 reader: extract a drum preset to WAV zones (for Tsucchi kit building)."""
import struct, subprocess, numpy as np

GEN = {0: 'startAddrsOffset', 4: 'startAddrsCoarse', 1: 'endAddrsOffset', 12: 'endAddrsCoarse',
       17: 'pan', 33: 'delayVolEnv', 34: 'attackVolEnv', 35: 'holdVolEnv', 36: 'decayVolEnv', 37: 'sustainVolEnv',
       38: 'releaseVolEnv', 41: 'instrument', 43: 'keyRange', 44: 'velRange', 48: 'initialAttenuation',
       51: 'coarseTune', 52: 'fineTune', 53: 'sampleID', 54: 'sampleModes', 56: 'scaleTuning',
       57: 'exclusiveClass', 58: 'overridingRootKey', 8: 'initialFilterFc'}


def chunks(buf, off, end):
    while off < end:
        cid = buf[off:off + 4]
        sz = struct.unpack('<I', buf[off + 4:off + 8])[0]
        yield cid, off + 8, sz
        off += 8 + sz + (sz & 1)


class SF:
    def __init__(self, path):
        d = self.d = open(path, 'rb').read()
        self.sub = {}
        for cid, o, sz in chunks(d, 12, len(d)):
            if cid == b'LIST':
                for c2, o2, s2 in chunks(d, o + 4, o + sz):
                    self.sub[c2] = (o2, s2)
        g = lambda k, fmt: [struct.unpack(fmt, d[o:o + struct.calcsize(fmt)])
                            for o in range(self.sub[k][0], self.sub[k][0] + self.sub[k][1], struct.calcsize(fmt))]
        self.phdr = g(b'phdr', '<20sHHHIII')
        self.pbag = g(b'pbag', '<HH')
        self.pgen = g(b'pgen', '<HH')
        self.inst = g(b'inst', '<20sH')
        self.ibag = g(b'ibag', '<HH')
        self.igen = g(b'igen', '<HH')
        self.shdr = g(b'shdr', '<20sIIIIIBbHH')
        self.smpl_off = self.sub[b'smpl'][0]

    @staticmethod
    def _gens(gl):
        out = {}
        for op, amt in gl:
            if op in (43, 44):
                out[op] = (amt & 0xFF, amt >> 8)
            else:
                out[op] = struct.unpack('<h', struct.pack('<H', amt))[0] if op not in (41, 53, 54, 57, 58) else amt
        return out

    def _zones(self, bags, gens, i0, i1, term):
        zones = []
        for b in range(i0, i1):
            g0, g1 = bags[b][0], bags[b + 1][0]
            zones.append(self._gens(gens[g0:g1]))
        glob = {}
        if zones and term not in zones[0]:
            glob = zones.pop(0)
        return glob, zones

    def preset(self, bank, prog):
        for i, p in enumerate(self.phdr[:-1]):
            if p[2] == bank and p[1] == prog:
                return i, p[0].split(b'\0')[0].decode('latin1')
        raise KeyError((bank, prog))

    def regions(self, bank, prog):
        """[(key_lo, key_hi, vel_lo, vel_hi, merged_gens, sample_index)]"""
        pi, _ = self.preset(bank, prog)
        pg, pz = self._zones(self.pbag, self.pgen, self.phdr[pi][3], self.phdr[pi + 1][3], 41)
        out = []
        for z in pz:
            z2 = dict(pg); z2.update(z)
            ii = z2[41]
            ig, iz = self._zones(self.ibag, self.igen, self.inst[ii][1], self.inst[ii + 1][1], 53)
            pk = z2.get(43, (0, 127)); pv = z2.get(44, (0, 127))
            for q in iz:
                q2 = dict(ig); q2.update(q)
                k = q2.get(43, (0, 127)); v = q2.get(44, (0, 127))
                k = (max(k[0], pk[0]), min(k[1], pk[1])); v = (max(v[0], pv[0]), min(v[1], pv[1]))
                if k[0] > k[1] or v[0] > v[1]:
                    continue
                gen = dict(q2)
                for add in (17, 48, 51, 52):          # preset level generators are added
                    if add in z2 and add not in (43, 44):
                        gen[add] = gen.get(add, 0) + z2[add]
                out.append((k[0], k[1], v[0], v[1], gen, q2[53]))
        return out

    def sample(self, si):
        name, start, end, ls, le, rate, pitch, corr, link, typ = self.shdr[si]
        if typ & 0x10:          # SF3: Ogg Vorbis stream [start, end) in bytes
            raw = self.d[self.smpl_off + start:self.smpl_off + end]
            pcm = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', 'pipe:0', '-f', 'f32le', '-ac', '1', '-'],
                                 input=raw, capture_output=True).stdout
            x = np.frombuffer(pcm, '<f4').copy()
        else:
            x = np.frombuffer(self.d[self.smpl_off + start * 2:self.smpl_off + end * 2], '<i2').astype(np.float32) / 32768
        return x, rate, pitch, corr, name.split(b'\0')[0].decode('latin1')
