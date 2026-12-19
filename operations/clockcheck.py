"""Local, read-only clock probe. This never sets time or contacts a time server."""
import json
from campaign.clock import stamp,tracking,uncertainty


def probe():
    sent,mono=stamp()
    try:
        raw=tracking()
        checked,last=stamp()
        row=dict(sent=sent,received=sent,sent_mono=mono,received_mono=mono,
                 checked=checked,checked_mono=last,tracking=raw)
        bound=uncertainty(row,dict(clock_source_verified='local diagnostic',uncertainty_ms=250))
        return dict(state='within_limit',checked=checked,uncertainty_ms=bound,eligible=False)
    except (ValueError,OSError,ArithmeticError) as exc:
        return dict(state='unverified',checked=sent,reason=str(exc),eligible=False)


if __name__=='__main__':
    result=probe()
    print(json.dumps(result))
    raise SystemExit(int(result['state']!='within_limit'))
