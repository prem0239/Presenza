CREATE INDEX directory_name ON people(name,id);
CREATE INDEX directory_roles ON people(role);
CREATE INDEX review_queue ON requests(state,created);
CREATE INDEX templates_by_kind ON templates(kind,approved);
