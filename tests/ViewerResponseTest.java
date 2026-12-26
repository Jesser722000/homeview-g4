// Run from the project root with:
// javac -d <temp-directory> g4-viewer/HVViewer.java tests/ViewerResponseTest.java
// java -Djava.awt.headless=true -Xmx64m -cp <temp-directory> ViewerResponseTest
import java.io.*;
import java.net.*;
import java.util.Arrays;

public class ViewerResponseTest {
    static class Source extends ByteArrayInputStream {
        boolean closed;
        Source(byte[] data) { super(data); }
        public int read(byte[] b, int off, int len) {
            return super.read(b, off, Math.min(len, 37));  // split network reads
        }
        public void close() { closed = true; }
    }

    static class Response extends URLConnection {
        Source source;
        int length;
        Response(byte[] data, int length) throws IOException {
            super(new URL("http://localhost/"));
            source = new Source(data);
            this.length = length;
        }
        public void connect() {}
        public InputStream getInputStream() { return source; }
        public int getContentLength() { return length; }
    }

    static void check(int size, int header) throws IOException {
        byte[] bytes = new byte[size];
        for (int i = 0; i < size; i++) bytes[i] = (byte) i;
        Response response = new Response(bytes, header);
        if (!Arrays.equals(bytes, HVViewer.readResponse(response)))
            throw new AssertionError("Wrong bytes at size " + size);
        if (!response.source.closed) throw new AssertionError("Stream left open");
    }

    public static void main(String[] args) throws IOException {
        check(0, 0);
        check(80, 80);
        check(242331, 242331);
        check(1048576, 1048576);
        check(1048577, 1048577);
        check(19000, -1);
        check(0, -1);
        check(64, Integer.MAX_VALUE);  // never allocate from an unbounded length
        Response shortRead = new Response(new byte[20], 21);
        try {
            HVViewer.readResponse(shortRead);
            throw new AssertionError("Accepted a truncated status response");
        } catch (EOFException expected) {
            if (!shortRead.source.closed) throw new AssertionError("Stream left open on error");
        }
        System.out.println("Response reader passed");
    }
}
