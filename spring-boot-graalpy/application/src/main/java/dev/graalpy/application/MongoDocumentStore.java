package dev.graalpy.application;

import com.mongodb.ErrorCategory;
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.ReturnDocument;
import com.mongodb.client.model.Sorts;
import com.mongodb.client.model.Updates;
import dev.graalpy.core.DocumentStore;
import org.bson.Document;
import org.bson.json.JsonMode;
import org.bson.json.JsonWriterSettings;

import java.util.StringJoiner;
import java.util.function.Supplier;

import static com.mongodb.client.model.Filters.eq;

/** {@link DocumentStore} on MongoDB. One instance (one connection pool) serves every Python context. */
class MongoDocumentStore implements DocumentStore {
    private static final JsonWriterSettings JSON = JsonWriterSettings.builder().outputMode(JsonMode.RELAXED).build();
    private static final String COUNTERS = "counters";

    private final MongoDatabase db;

    MongoDocumentStore(MongoClient client, String database) {
        this.db = client.getDatabase(database);
    }

    @Override
    public String find(String collection, String filterJson) {
        var out = new StringJoiner(",", "[", "]");
        for (Document d : db.getCollection(collection).find(Document.parse(filterJson)).sort(Sorts.ascending("_id"))) {
            out.add(d.toJson(JSON));
        }
        return out.toString();
    }

    @Override
    public long nextId(String collection) {
        Document counter = db.getCollection(COUNTERS).findOneAndUpdate(eq("_id", collection), Updates.inc("seq", 1L),
                new FindOneAndUpdateOptions().upsert(true).returnDocument(ReturnDocument.AFTER));
        return counter.get("seq", Number.class).longValue();
    }

    @Override
    public String insert(String collection, String documentJson) {
        return write(() -> {
            db.getCollection(collection).insertOne(Document.parse(documentJson));
            return OK;
        });
    }

    @Override
    public String replace(String collection, String filterJson, String documentJson) {
        return write(() -> db.getCollection(collection)
                .replaceOne(Document.parse(filterJson), Document.parse(documentJson))
                .getMatchedCount() == 0 ? MISSING : OK);
    }

    @Override
    public boolean delete(String collection, String filterJson) {
        return db.getCollection(collection).deleteOne(Document.parse(filterJson)).getDeletedCount() > 0;
    }

    @Override
    public void ensureIndex(String collection, String keysJson, String optionsJson) {
        Document options = Document.parse(optionsJson);
        var index = new IndexOptions().unique(options.getBoolean("unique", false));
        Document partial = options.get("partial", Document.class);
        if (partial != null) index.partialFilterExpression(partial);
        db.getCollection(collection).createIndex(Document.parse(keysJson), index);
    }

    private static String write(Supplier<String> operation) {
        try {
            return operation.get();
        } catch (MongoWriteException e) {
            if (e.getError().getCategory() == ErrorCategory.DUPLICATE_KEY) return DUPLICATE;
            throw e;
        }
    }

    @Override
    public String toString() { return "MongoDB database '" + db.getName() + "'"; }
}
