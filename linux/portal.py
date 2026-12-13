"""One non-persistent, user-selected stream. No files, audio or network."""
import base64
import json
import os
import secrets
import select
import sys
import time
import gi

for name, version in (("Gst","1.0"), ("GstVideo","1.0"), ("GstApp","1.0"), ("GdkPixbuf","2.0")):
    gi.require_version(name, version)
from gi.repository import Gio, GLib, Gst, GstVideo, GstApp, GdkPixbuf

GLib.set_prgname("local.gemini.Linux")
GLib.set_application_name("Gemini Linux")
Gst.init(None)
DEST = "org.freedesktop.portal.Desktop"
OBJ = "/org/freedesktop/portal/desktop"
CAST = "org.freedesktop.portal.ScreenCast"
SESSION = "org.freedesktop.portal.Session"
V = GLib.Variant


class Cancelled(Exception):
    pass


class Portal:
    def __init__(self):
        self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.session = None
        self.closed = False
        self.loop = GLib.MainLoop()

    def on_close(self, *_):
        self.closed = True
        self.loop.quit()

    def request(self, method, signature, args, options):
        token = 'gemini' + secrets.token_hex(12)
        options['handle_token'] = V('s', token)
        owner = self.conn.get_unique_name()[1:].replace('.', '_')
        path = OBJ + '/request/' + owner + '/' + token
        answer = []

        def response(conn, sender, obj, interface, name, params, *rest):
            if obj == path:
                answer.append(params.unpack())
                self.loop.quit()

        watch = self.conn.signal_subscribe(DEST, 'org.freedesktop.portal.Request',
                 'Response', None, None, Gio.DBusSignalFlags.NONE, response)
        try:
            path, = self.conn.call_sync(DEST, OBJ, CAST, method,
                     V(signature, (*args, options)), GLib.VariantType.new('(o)'),
                     Gio.DBusCallFlags.NONE, 15000, None).unpack()
            self.loop.run()
        finally:
            self.conn.signal_unsubscribe(watch)
        if self.closed or not answer or answer[0][0] == 1:
            raise Cancelled()
        if answer[0][0]:
            raise RuntimeError(method)
        return answer[0][1]

    def open(self):
        self.session = self.request('CreateSession', '(a{sv})', (),
            {'session_handle_token': V('s','gemini'+secrets.token_hex(12))})['session_handle']
        self.conn.signal_subscribe(DEST, SESSION, 'Closed', self.session, None,
                                   Gio.DBusSignalFlags.NONE, self.on_close)
        self.request('SelectSources','(oa{sv})',(self.session,), {
            'types':V('u', 3), 'multiple':V('b', False), 'cursor_mode':V('u',2),
            'persist_mode':V('u', 0)})
        streams = self.request('Start','(osa{sv})',(self.session,''),{})['streams']
        if len(streams) != 1:
            raise Cancelled()
        node, meta = streams[0]
        reply, fds = self.conn.call_with_unix_fd_list_sync(DEST,OBJ,CAST,'OpenPipeWireRemote',
                      V('(oa{sv})',(self.session,{})),GLib.VariantType.new('(h)'),
                      Gio.DBusCallFlags.NONE,15000,None,None)
        fd = fds.get(reply.unpack()[0])
        serial = meta.get('pipewire-serial')
        target = 'target-object='+str(int(serial)) if serial else 'path='+str(int(node))
        return f'pipewiresrc fd={fd} {target} do-timestamp=true', meta.get('source_type',2)

    def close(self):
        if self.session and not self.closed:
            try:
                self.conn.call_sync(DEST,self.session,SESSION,'Close',None,None,
                                    Gio.DBusCallFlags.NONE,1000,None)
            except GLib.Error:
                pass


class Frames:
    def __init__(self, source):
        self.pipeline = Gst.parse_launch(source + ' ! queue leaky=downstream max-size-buffers=1'
            ' ! videorate drop-only=true max-rate=5 ! videoconvert ! video/x-raw,format=RGB ! appsink name=frames sync=false max-buffers=1 drop=true')
        self.sink = self.pipeline.get_by_name('frames')
        self.bus = self.pipeline.get_bus()
        self.image = None

    def start(self):
        if self.pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            raise RuntimeError("pipewire startup")

    def check(self):
        m = self.bus.pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
        if m is not None:
            raise RuntimeError("stream ended")

    def render(self, preview):
        self.check()
        sample = self.sink.try_pull_sample(250 * Gst.MSECOND if self.image else 8 * Gst.SECOND)
        if sample:
            info = GstVideo.VideoInfo.new_from_caps(sample.get_caps())
            b = sample.get_buffer()
            meta = GstVideo.buffer_get_video_meta(b)
            stride = (meta or info).stride[0]
            offset = (meta or info).offset[0]
            length = (info.height-1)*stride + info.width*3
            if stride < info.width*3 or offset+length > b.get_size():
                raise RuntimeError("invalid video frame")
            pixels = GLib.Bytes.new(b.extract_dup(offset,length))
            self.image = GdkPixbuf.Pixbuf.new_from_bytes(pixels,GdkPixbuf.Colorspace.RGB,False,8,
                                                        info.width,info.height,stride)
        self.check()
        if not self.image:
            raise RuntimeError('no video frame')
        image = self.image
        width, height = image.get_width(), image.get_height()
        scale = min(320/width,200/height,1) if preview else min(1920/max(width,height),1)
        if scale < 1:
            image = image.scale_simple(max(1,round(width*scale)),max(1,round(height*scale)),
                                       GdkPixbuf.InterpType.BILINEAR)
        ok, data = image.save_to_bufferv('png', ['compression'], ['2'])
        if not ok:
            raise RuntimeError('PNG encoding failed')
        return 'data:image/png;base64,' + base64.b64encode(data).decode('ascii')

    def close(self):
        self.pipeline.set_state(Gst.State.NULL)
        self.image = None


def serve(source, kind, portal):
    frames = Frames(source)
    ctx = GLib.MainContext.default()
    try:
        frames.start()
        deadline = time.monotonic() + 60
        preview = True
        while True:
            while ctx.pending():
                ctx.iteration(False)
            if portal.closed or time.monotonic() >= deadline:
                return
            frames.check()
            if not preview:
                if not select.select([sys.stdin],[],[],0.2)[0]:
                    continue
                if sys.stdin.readline().strip() != 'frame':
                    return
                deadline = time.monotonic() + 90
            image = frames.render(preview)
            while ctx.pending():
                ctx.iteration(False)
            if portal.closed:
                return
            print(json.dumps({'kind':kind, 'image': image}),flush=True)
            del image
            preview = False
    finally:
        frames.close()


def main():
    session = Portal()
    try:
        src, kind = session.open()
        serve(src,kind,session)
    except (Cancelled, BrokenPipeError):
        return
    finally:
        session.close()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('ScreenCast:',type(exc).__name__, file=sys.stderr)
        sys.exit(1)
