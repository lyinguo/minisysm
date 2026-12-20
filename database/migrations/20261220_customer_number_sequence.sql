-- Customer codes are independent of editable document numbering rules.
-- No existing customer data is rewritten. The first save initializes the counter.
CREATE TABLE IF NOT EXISTS psi_customer_number_sequence (
    sequence_key VARCHAR(24) NOT NULL PRIMARY KEY,
    last_issued BIGINT NOT NULL
) ENGINE=InnoDB;
