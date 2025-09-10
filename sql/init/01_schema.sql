CREATE TABLE IF NOT EXISTS files (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  filename VARCHAR(255) NOT NULL,
  src VARCHAR(100) NOT NULL,          
  received_at DATETIME NOT NULL,
  stored_path VARCHAR(500) NOT NULL,  
  UNIQUE KEY uq_filename (filename)
);

CREATE TABLE IF NOT EXISTS prices (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  commodity VARCHAR(120) NOT NULL,
  location  VARCHAR(120),
  incoterm  VARCHAR(20),
  currency  VARCHAR(10),
  unit      VARCHAR(40),
  price     DECIMAL(18,6) NOT NULL,
  quote_date DATE NOT NULL,
  source_file_id BIGINT NOT NULL,
  FOREIGN KEY (source_file_id) REFERENCES files(id),
  INDEX idx_prices (commodity, quote_date)
);
