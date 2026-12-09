import com.cburch.logisim.circuit.Circuit;
import com.cburch.logisim.comp.Component;
import com.cburch.logisim.comp.EndData;
import com.cburch.logisim.data.AttributeSet;
import com.cburch.logisim.file.Loader;
import com.cburch.logisim.file.LogisimFile;
import java.io.File;

/**
 * Print every component's real bounds / port offsets as Logisim sees them.
 * Useful for re-checking geometry after a Logisim upgrade.
 *
 * Usage: java -Djava.awt.headless=true -cp "<render-dir>;<logisim.jar>" \
 *            DumpPorts <project.circ>
 */
public class DumpPorts {
    public static void main(String[] args) {
        try {
            if (args.length < 1) {
                System.err.println("usage: DumpPorts <project.circ>");
                System.exit(2);
            }
            Loader loader = new Loader(null);
            LogisimFile lf = loader.openLogisimFile(new File(args[0]));
            for (Circuit c : lf.getCircuits()) {
                System.out.println("CIRCUIT " + c.getName());
                for (Component comp : c.getNonWires()) {
                    int lx = comp.getLocation().getX(), ly = comp.getLocation().getY();
                    System.out.println("COMP " + comp.getFactory().getName()
                            + " loc=(" + lx + "," + ly + ")"
                            + " bounds=" + comp.getBounds());
                    AttributeSet as = comp.getAttributeSet();
                    if (!as.getAttributes().isEmpty()) {
                        StringBuilder sb = new StringBuilder("  attrs:");
                        for (var a : as.getAttributes()) {
                            try {
                                sb.append(" ").append(a.getName()).append("=").append(as.getValue(a));
                            } catch (Exception e) {
                                sb.append(" ").append(a.getName()).append("=?");
                            }
                        }
                        System.out.println(sb);
                    }
                    for (EndData e : comp.getEnds()) {
                        var p = e.getLocation();
                        System.out.println("  PORT " + e.getWidth().getWidth()
                                + " at (" + (p.getX() - lx) + "," + (p.getY() - ly) + ")");
                    }
                }
            }
            System.exit(0);
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
    }
}
