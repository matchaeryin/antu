package com.antu.guide

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/** 等待网页端发送任务时的轮询间隔 */
private const val POLL_MS = 3000L

data class GuideStep(
    val action: String,
    val duration: String,
    val condition: String,
    val warning: String,
)

data class GuideTask(
    val id: String,
    val title: String,
    val steps: List<GuideStep>,
    val states: MutableList<String>,
)

sealed interface Screen {
    data object Waiting : Screen
    data class Ready(val task: GuideTask) : Screen
    data class Guiding(val task: GuideTask, val index: Int) : Screen
    data class Finished(val task: GuideTask) : Screen
    data class Failed(val message: String) : Screen
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // 引导过程中保持屏幕常亮，避免息屏打断操作
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setShowWhenLocked(true)
        setTurnScreenOn(true)
        setContent {
            MaterialTheme(colorScheme = darkColorScheme()) {
                AntuScreen()
            }
        }
    }
}

@Composable
private fun AntuScreen() {
    val scope = rememberCoroutineScope()
    var screen by remember { mutableStateOf<Screen>(Screen.Waiting) }

    // 待机时轮询「最近配对的复现任务」，网页端生成配对码后自动出现
    LaunchedEffect(Unit) {
        while (true) {
            if (screen is Screen.Waiting) {
                val task = withContext(Dispatchers.IO) {
                    runCatching { AntuApi.active() }.getOrNull()
                }
                if (task != null && task.steps.isNotEmpty()) {
                    screen = Screen.Ready(task)
                }
            }
            delay(POLL_MS)
        }
    }

    val onTap: () -> Unit = {
        when (val s = screen) {
            is Screen.Waiting -> scope.launch {
                val task = withContext(Dispatchers.IO) {
                    runCatching { AntuApi.active() }.getOrNull()
                }
                if (task != null && task.steps.isNotEmpty()) {
                    screen = Screen.Ready(task)
                } else {
                    screen = Screen.Failed("还没有收到清单，请在网页端生成配对码")
                }
            }
            is Screen.Failed -> screen = Screen.Waiting
            is Screen.Ready -> {
                // 中途重开时从第一个未完成步骤继续，而不是回到第 1 步
                val first = s.task.states.indexOfFirst { it != "done" }
                screen = if (first < 0) Screen.Finished(s.task) else Screen.Guiding(s.task, first)
            }
            is Screen.Guiding -> {
                s.task.states[s.index] = "done"
                val next = s.index + 1
                if (next >= s.task.steps.size) {
                    screen = Screen.Finished(s.task)
                } else {
                    screen = Screen.Guiding(s.task, next)
                }
                scope.launch(Dispatchers.IO) {
                    runCatching { AntuApi.pushProgress(s.task) }
                }
            }
            is Screen.Finished -> screen = Screen.Waiting
        }
    }

    val focusRequester = remember { FocusRequester() }
    LaunchedEffect(Unit) { focusRequester.requestFocus() }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.Black)
            .focusRequester(focusRequester)
            .focusable()
            .onKeyEvent { event ->
                if (event.type == KeyEventType.KeyDown &&
                    (event.key == Key.Enter || event.key == Key.DirectionCenter)
                ) {
                    onTap()
                    true
                } else {
                    false
                }
            }
            .clickable { onTap() }
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(top = 80.dp, bottom = 88.dp, start = 28.dp, end = 28.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = "按图索骥",
                color = Color(0xFF2DD4BF),
                fontSize = 15.sp,
                fontWeight = FontWeight.SemiBold,
                letterSpacing = 3.sp
            )
            Spacer(Modifier.height(24.dp))

            when (val s = screen) {
                is Screen.Waiting -> {
                    Text("等待复现清单", color = Color.White, fontSize = 22.sp)
                    Spacer(Modifier.height(10.dp))
                    Text(
                        "网页端生成配对码后自动同步\n点击可手动刷新",
                        color = Color(0xFF667085),
                        fontSize = 13.sp,
                        textAlign = TextAlign.Center
                    )
                }

                is Screen.Ready -> {
                    Text(s.task.title, color = Color.White, fontSize = 20.sp,
                        fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center)
                    Spacer(Modifier.height(10.dp))
                    Text("共 ${s.task.steps.size} 步 · 源自论文方法",
                        color = Color(0xFF98A2B3), fontSize = 13.sp)
                    Spacer(Modifier.height(20.dp))
                    Text("点击开始", color = Color(0xFF2DD4BF), fontSize = 16.sp)
                }

                is Screen.Guiding -> {
                    val step = s.task.steps[s.index]
                    Text("步骤 ${s.index + 1} / ${s.task.steps.size}",
                        color = Color(0xFF667085), fontSize = 13.sp)
                    Spacer(Modifier.height(14.dp))
                    Text(
                        text = step.action,
                        color = Color.White,
                        fontSize = 20.sp,
                        fontWeight = FontWeight.Medium,
                        textAlign = TextAlign.Center,
                        lineHeight = 28.sp
                    )
                    val meta = listOf(step.duration, step.condition)
                        .filter { it.isNotBlank() }
                        .joinToString(" · ")
                    if (meta.isNotBlank()) {
                        Spacer(Modifier.height(10.dp))
                        Text(meta, color = Color(0xFF98A2B3), fontSize = 13.sp)
                    }
                    if (step.warning.isNotBlank()) {
                        Spacer(Modifier.height(8.dp))
                        Text("⚠ ${step.warning}", color = Color(0xFFF79009),
                            fontSize = 12.sp, textAlign = TextAlign.Center)
                    }
                    Spacer(Modifier.height(20.dp))
                    Text("点击完成并继续", color = Color(0xFF2DD4BF), fontSize = 14.sp)
                }

                is Screen.Finished -> {
                    Text("复现完成", color = Color(0xFF2DD4BF), fontSize = 26.sp,
                        fontWeight = FontWeight.Bold)
                    Spacer(Modifier.height(10.dp))
                    Text("共完成 ${s.task.steps.size} 步，进度已同步到网页端",
                        color = Color(0xFF98A2B3), fontSize = 13.sp,
                        textAlign = TextAlign.Center)
                    Spacer(Modifier.height(18.dp))
                    Text("点击返回待机", color = Color(0xFF667085), fontSize = 12.sp)
                }

                is Screen.Failed -> {
                    Text(s.message, color = Color(0xFFF79009), fontSize = 14.sp,
                        textAlign = TextAlign.Center)
                    Spacer(Modifier.height(12.dp))
                    Text("点击重试", color = Color(0xFF667085), fontSize = 12.sp)
                }
            }
        }

        Text(
            text = BuildConfig.SERVER_BASE_URL,
            color = Color(0xFF344054),
            fontSize = 11.sp,
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(bottom = 32.dp)
        )
    }
}

/** 极简 HTTP 客户端：只拉取最新配对任务、回传进度 */
private object AntuApi {
    private val base = BuildConfig.SERVER_BASE_URL

    fun active(): GuideTask? {
        val conn = (URL("$base/api/device/active").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 6000
            readTimeout = 8000
        }
        return try {
            if (conn.responseCode == 404) return null
            val body = conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val root = JSONObject(body)
            val plan = root.optJSONObject("plan") ?: return null
            val arr = plan.optJSONArray("steps") ?: JSONArray()
            val steps = ArrayList<GuideStep>()
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                steps.add(
                    GuideStep(
                        action = o.optString("action"),
                        duration = o.optString("duration"),
                        condition = o.optString("condition"),
                        warning = o.optString("warning"),
                    )
                )
            }
            val states = MutableList(steps.size) { "pending" }
            val items = root.optJSONObject("progress")?.optJSONArray("items")
            if (items != null) {
                for (i in 0 until minOf(items.length(), states.size)) {
                    states[i] = items.getJSONObject(i).optString("state", "pending")
                }
            }
            GuideTask(
                id = root.getString("id"),
                title = root.optString("title", "复现实验"),
                steps = steps,
                states = states,
            )
        } finally {
            conn.disconnect()
        }
    }

    fun pushProgress(task: GuideTask) {
        val items = JSONArray()
        task.states.forEachIndexed { i, st ->
            items.put(
                JSONObject()
                    .put("index", i)
                    .put("state", st)
                    .put("seconds", 0)
                    .put("note", "")
            )
        }
        val firstPending = task.states.indexOfFirst { it != "done" }
        val body = JSONObject()
            .put("current", if (firstPending < 0) task.states.size else firstPending)
            .put("items", items)
        val conn = (URL("$base/api/repro/${task.id}/progress").openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            doOutput = true
            connectTimeout = 6000
            readTimeout = 8000
            setRequestProperty("Content-Type", "application/json; charset=utf-8")
        }
        try {
            conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            conn.responseCode
        } finally {
            conn.disconnect()
        }
    }
}
