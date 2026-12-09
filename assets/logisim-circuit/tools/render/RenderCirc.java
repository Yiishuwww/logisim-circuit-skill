import com.cburch.logisim.circuit.Circuit;
import com.cburch.logisim.circuit.CircuitState;
import com.cburch.logisim.comp.ComponentDrawContext;
import com.cburch.logisim.data.Bounds;
import com.cburch.logisim.file.Loader;
import com.cburch.logisim.file.LogisimFile;
import com.cburch.logisim.proj.Project;

import javax.imageio.ImageIO;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.File;

/**
 * Render every circuit of a .circ project to PNG using Logisim's own painters.
 *
 * Usage: java -Djava.awt.headless=true -cp "<render-dir>;<logisim.jar>" \
 *            RenderCirc <project.circ> <out-dir> [scale]
 *
 * Works without opening a window and always exits, so it is safe in scripts.
 */
public class RenderCirc {

    public static void main(String[] args) {
        try {
            if (args.length < 2) {
                System.err.println("usage: RenderCirc <project.circ> <out-dir> [scale]");
                System.exit(2);
            }
            String path = args[0];
            File outDir = new File(args[1]);
            double scale = args.length > 2 ? Double.parseDouble(args[2]) : 2.0;
            outDir.mkdirs();

            Loader loader = new Loader(null);
            LogisimFile lf = loader.openLogisimFile(new File(path));
            Project proj = new Project(lf);
            for (Object o : lf.getCircuits()) {
                Circuit c = (Circuit) o;
                File out = new File(outDir, c.getName() + ".png");
                render(proj, c, out, scale);
                System.out.println("rendered " + c.getName() + " -> " + out);
            }
            System.exit(0);
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
    }

    static void render(Project proj, Circuit circ, File out, double scale) throws Exception {
        BufferedImage probe = new BufferedImage(8, 8, BufferedImage.TYPE_INT_RGB);
        Graphics pg = probe.getGraphics();
        Bounds bds = circ.getBounds(pg).expand(40);
        int w = (int) Math.round(bds.getWidth() * scale);
        int h = (int) Math.round(bds.getHeight() * scale);
        BufferedImage img = new BufferedImage(Math.max(w, 40), Math.max(h, 40), BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_STROKE_CONTROL, RenderingHints.VALUE_STROKE_PURE);
        g.setColor(Color.WHITE);
        g.fillRect(0, 0, img.getWidth(), img.getHeight());
        g.scale(scale, scale);
        g.translate(-bds.getX(), -bds.getY());

        CircuitState st = proj.getCircuitState(circ);
        ComponentDrawContext ctx = new ComponentDrawContext(null, circ, st, g, g, false);
        circ.draw(ctx, null);
        g.dispose();
        ImageIO.write(img, "png", out);
    }
}
