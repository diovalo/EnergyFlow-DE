import java.nio.file.*;
import java.util.Properties;
import java.sql.*;

class CheckJdbc {
    public static void main(String[] args) throws Exception {
        Properties settings = new Properties();
        try (var input = Files.newInputStream(Path.of(".env"))) {
            settings.load(input);
        }
        String port = settings.getProperty("ENERGYFLOW_PORT", "5432");
        String url = "jdbc:postgresql://127.0.0.1:" + Integer.parseInt(port) + "/energyflow";
        try (var db = DriverManager.getConnection(url, "energyflow_app",
                settings.getProperty("ENERGYFLOW_PASSWORD"))) {
            db.setReadOnly(true);
            try (var sql = db.createStatement();
                 var rows = sql.executeQuery("SELECT count(*) FROM mart.hourly")) {
                rows.next();
                System.out.println("PostgreSQL JDBC " + db.getMetaData().getDriverVersion()
                        + " | hourly rows " + rows.getLong(1));
            }
        }
    }
}
