package com.helpagent.app.data

import android.content.ContentValues
import com.helpagent.app.core.LibraryStats
import com.helpagent.app.core.PromptEngine
import com.helpagent.app.core.QuizAttempt
import com.helpagent.app.core.QuizOption
import com.helpagent.app.core.QuizQuestion
import com.helpagent.app.core.QuizSet
import org.json.JSONObject

data class DraftOption(val text: String, val isCorrect: Boolean)

data class DraftQuestion(
    val type: String,
    val prompt: String,
    val explanation: String,
    val options: List<DraftOption>,
)

class LibraryRepository(private val db: HelpAgentDb) {

    fun listQuizzes(): List<QuizSet> {
        val out = mutableListOf<QuizSet>()
        db.readableDatabase.rawQuery(
            "SELECT id, title, description, difficulty, created_at FROM quizzes ORDER BY created_at DESC, id DESC",
            null,
        ).use { c ->
            while (c.moveToNext()) {
                val id = c.getLong(0)
                out.add(
                    QuizSet(
                        id = id,
                        title = c.getString(1),
                        description = c.getString(2),
                        difficulty = c.getString(3),
                        createdAt = c.getLong(4),
                        questions = loadQuestions(id),
                    )
                )
            }
        }
        return out
    }

    fun getQuiz(quizId: Long): QuizSet? {
        db.readableDatabase.rawQuery(
            "SELECT id, title, description, difficulty, created_at FROM quizzes WHERE id = ?",
            arrayOf(quizId.toString()),
        ).use { c ->
            if (!c.moveToFirst()) return null
            return QuizSet(
                id = c.getLong(0),
                title = c.getString(1),
                description = c.getString(2),
                difficulty = c.getString(3),
                createdAt = c.getLong(4),
                questions = loadQuestions(quizId),
            )
        }
    }

    private fun loadQuestions(quizId: Long): List<QuizQuestion> {
        val out = mutableListOf<QuizQuestion>()
        db.readableDatabase.rawQuery(
            """
            SELECT id, quiz_id, type, prompt, explanation
            FROM questions WHERE quiz_id = ? ORDER BY position ASC, id ASC
            """.trimIndent(),
            arrayOf(quizId.toString()),
        ).use { c ->
            while (c.moveToNext()) {
                val qid = c.getLong(0)
                out.add(
                    QuizQuestion(
                        id = qid,
                        quizId = c.getLong(1),
                        type = c.getString(2),
                        prompt = c.getString(3),
                        explanation = c.getString(4),
                        options = loadOptions(qid),
                    )
                )
            }
        }
        return out
    }

    private fun loadOptions(questionId: Long): List<QuizOption> {
        val out = mutableListOf<QuizOption>()
        db.readableDatabase.rawQuery(
            """
            SELECT id, question_id, text, is_correct
            FROM options WHERE question_id = ? ORDER BY position ASC, id ASC
            """.trimIndent(),
            arrayOf(questionId.toString()),
        ).use { c ->
            while (c.moveToNext()) {
                out.add(
                    QuizOption(
                        id = c.getLong(0),
                        questionId = c.getLong(1),
                        text = c.getString(2),
                        isCorrect = c.getInt(3) == 1,
                    )
                )
            }
        }
        return out
    }

    fun saveQuiz(
        title: String,
        description: String,
        difficulty: String,
        questions: List<DraftQuestion>,
    ): QuizSet {
        val writable = db.writableDatabase
        val now = System.currentTimeMillis()
        writable.beginTransaction()
        val quizId: Long
        try {
            val qcv = ContentValues().apply {
                put("title", title.trim())
                put("description", description.trim())
                put("difficulty", difficulty.lowercase().ifBlank { "medium" })
                put("created_at", now)
            }
            quizId = writable.insertOrThrow("quizzes", null, qcv)
            questions.forEachIndexed { qIdx, q ->
                val cv = ContentValues().apply {
                    put("quiz_id", quizId)
                    put("position", qIdx)
                    put("type", q.type)
                    put("prompt", q.prompt.trim())
                    put("explanation", q.explanation.trim())
                }
                val questionId = writable.insertOrThrow("questions", null, cv)
                q.options.forEachIndexed { oIdx, opt ->
                    val ocv = ContentValues().apply {
                        put("question_id", questionId)
                        put("position", oIdx)
                        put("text", opt.text.trim())
                        put("is_correct", if (opt.isCorrect) 1 else 0)
                    }
                    writable.insertOrThrow("options", null, ocv)
                }
            }
            writable.setTransactionSuccessful()
        } finally {
            writable.endTransaction()
        }
        return requireNotNull(getQuiz(quizId))
    }

    fun deleteQuiz(quizId: Long) {
        db.writableDatabase.delete("quizzes", "id = ?", arrayOf(quizId.toString()))
    }

    fun recordAttempt(quiz: QuizSet, answers: Map<Long, Long>): QuizAttempt {
        val (score, total, percent) = PromptEngine.gradeQuiz(quiz, answers)
        val now = System.currentTimeMillis()
        val json = JSONObject()
        answers.forEach { (qId, oId) -> json.put(qId.toString(), oId) }
        val cv = ContentValues().apply {
            put("quiz_id", quiz.id)
            put("score", score)
            put("total", total)
            put("percent", percent)
            put("answers_json", json.toString())
            put("created_at", now)
        }
        val id = db.writableDatabase.insertOrThrow("attempts", null, cv)
        return QuizAttempt(id, quiz.id, quiz.title, score, total, percent, answers, now)
    }

    fun listAttempts(limit: Int = 20): List<QuizAttempt> {
        val out = mutableListOf<QuizAttempt>()
        db.readableDatabase.rawQuery(
            """
            SELECT a.id, a.quiz_id, q.title, a.score, a.total, a.percent, a.answers_json, a.created_at
            FROM attempts a
            JOIN quizzes q ON q.id = a.quiz_id
            ORDER BY a.created_at DESC, a.id DESC
            LIMIT ?
            """.trimIndent(),
            arrayOf(limit.toString()),
        ).use { c ->
            while (c.moveToNext()) {
                out.add(
                    QuizAttempt(
                        id = c.getLong(0),
                        quizId = c.getLong(1),
                        quizTitle = c.getString(2),
                        score = c.getInt(3),
                        total = c.getInt(4),
                        percent = c.getInt(5),
                        answers = parseAnswers(c.getString(6)),
                        createdAt = c.getLong(7),
                    )
                )
            }
        }
        return out
    }

    fun stats(): LibraryStats {
        val r = db.readableDatabase
        val quizzes = queryInt(r, "SELECT COUNT(id) FROM quizzes")
        val questions = queryInt(r, "SELECT COUNT(id) FROM questions")
        val attempts = queryInt(r, "SELECT COUNT(id) FROM attempts")
        val avg = if (attempts == 0) {
            null
        } else {
            r.rawQuery("SELECT AVG(percent) FROM attempts", null).use { c ->
                if (c.moveToFirst() && !c.isNull(0)) c.getDouble(0).toInt() else null
            }
        }
        return LibraryStats(quizzes, questions, attempts, avg)
    }

    fun seedStarterSetsIfEmpty() {
        if (stats().quizzes > 0) return
        saveQuiz(
            title = "Algebra Midterm Practice",
            description = "Quadratic equations, factoring, and vertex form",
            difficulty = "medium",
            questions = listOf(
                DraftQuestion(
                    type = "mcq",
                    prompt = "Solve for x:  2x² − 8x + 6 = 0",
                    explanation = "Divide both sides by 2: x² − 4x + 3 = 0. Factor as (x − 1)(x − 3) = 0, so x = 1 or x = 3.",
                    options = listOf(
                        DraftOption("x = 1 or x = 3", true),
                        DraftOption("x = -1 or x = -3", false),
                        DraftOption("x = 2 or x = 4", false),
                        DraftOption("No real solutions", false),
                    ),
                ),
                DraftQuestion(
                    type = "mcq",
                    prompt = "What is the vertex of y = (x − 2)² + 5?",
                    explanation = "In vertex form y = (x − h)² + k, the vertex is (h, k) = (2, 5).",
                    options = listOf(
                        DraftOption("(2, 5)", true),
                        DraftOption("(-2, 5)", false),
                        DraftOption("(2, -5)", false),
                        DraftOption("(5, 2)", false),
                    ),
                ),
            ),
        )
        saveQuiz(
            title = "Python Data Structures",
            description = "Lists, dicts, sets, and time complexity essentials",
            difficulty = "easy",
            questions = listOf(
                DraftQuestion(
                    type = "true_false",
                    prompt = "Dictionary key lookup in Python is O(1) on average.",
                    explanation = "Python dicts use open-addressed hash tables giving amortized O(1) average lookup.",
                    options = listOf(
                        DraftOption("True", true),
                        DraftOption("False", false),
                    ),
                ),
                DraftQuestion(
                    type = "mcq",
                    prompt = "Which built-in collection preserves insertion order and forbids duplicates best via keys?",
                    explanation = "Since Python 3.7, dict preserves insertion order and keys are unique (sets do not preserve order).",
                    options = listOf(
                        DraftOption("dict.fromkeys(items)", true),
                        DraftOption("set(items)", false),
                        DraftOption("frozenset(items)", false),
                        DraftOption("tuple(items)", false),
                    ),
                ),
            ),
        )
    }

    private fun queryInt(db: android.database.sqlite.SQLiteDatabase, sql: String): Int {
        db.rawQuery(sql, null).use { c ->
            return if (c.moveToFirst()) c.getInt(0) else 0
        }
    }

    private fun parseAnswers(raw: String?): Map<Long, Long> {
        if (raw.isNullOrBlank()) return emptyMap()
        return runCatching {
            val obj = JSONObject(raw)
            val map = HashMap<Long, Long>()
            val keys = obj.keys()
            while (keys.hasNext()) {
                val k = keys.next()
                val qId = k.toLongOrNull() ?: continue
                map[qId] = obj.optLong(k)
            }
            map
        }.getOrDefault(emptyMap())
    }
}
