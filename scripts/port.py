#!/usr/bin/env python3
from __future__ import annotations
import json, re, shutil
from pathlib import Path

root = Path.cwd()
(root / "build.gradle").write_text("""plugins {
    id 'fabric-loom' version '1.7.4'
    id 'maven-publish'
}
version = project.mod_version
group = project.maven_group
base { archivesName = project.archives_base_name }
repositories {
    maven { url = 'https://maven.fabricmc.net/' }
    maven { url = 'https://maven.shedaniel.me/' }
    maven { url = 'https://maven.terraformersmc.com/releases/' }
    maven { url = 'https://api.modrinth.com/maven' }
    maven { url = 'https://maven.bawnorton.com/releases' }
}
dependencies {
    minecraft 'com.mojang:minecraft:' + project.minecraft_version
    mappings 'net.fabricmc:yarn:' + project.yarn_mappings + ':v2'
    modImplementation 'net.fabricmc:fabric-loader:' + project.loader_version
    modImplementation 'net.fabricmc.fabric-api:fabric-api:' + project.fabric_version
    modImplementation 'maven.modrinth:Nv2fQJo5:817Sc9Lc'
    modImplementation 'me.shedaniel.cloth:cloth-config-fabric:' + project.cloth_config_version
    modApi 'maven.modrinth:mOgUt4GM:v6Xx3fbU'
    include(implementation(annotationProcessor('io.github.llamalad7:mixinextras-fabric:0.4.1')))
    include(implementation(annotationProcessor('com.github.bawnorton.mixinsquared:mixinsquared-fabric:0.2.0-beta.6')))
    testImplementation 'org.junit.jupiter:junit-jupiter-api:5.10.1'
    testImplementation 'org.junit.jupiter:junit-jupiter-params:5.10.1'
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine:5.10.1'
}
test { useJUnitPlatform() }
processResources {
    inputs.property 'version', project.version
    filesMatching('fabric.mod.json') { expand(version: project.version) }
}
tasks.withType(JavaCompile).configureEach {
    options.release = 21
    options.encoding = 'UTF-8'
}
java {
    withSourcesJar()
    sourceCompatibility = JavaVersion.VERSION_21
    targetCompatibility = JavaVersion.VERSION_21
}
publishing { publications { mavenJava(MavenPublication) { from components.java } } }
""", encoding="utf-8")

(root / "gradle.properties").write_text("""org.gradle.jvmargs=-Xmx4G -Dfile.encoding=UTF-8
org.gradle.parallel=true
minecraft_version=1.21.1
yarn_mappings=1.21.1+build.3
loader_version=0.16.10
mod_version=0.2.1+mc1.21.1
maven_group=com.igrium.replayfps
archives_base_name=replayfps
fabric_version=0.116.18+1.21.1
cloth_config_version=15.0.140
""", encoding="utf-8")
(root / "settings.gradle").write_text("""pluginManagement {
    repositories {
        maven { url = 'https://maven.fabricmc.net/' }
        maven { url = 'https://maven.bawnorton.com/releases' }
        gradlePluginPortal()
        mavenCentral()
    }
}
rootProject.name = 'replayfps'
""", encoding="utf-8")
wrapper = root / "gradle/wrapper/gradle-wrapper.properties"
if wrapper.exists():
    wrapper.write_text("""distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\\://services.gradle.org/distributions/gradle-8.8-bin.zip
networkTimeout=30000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
""", encoding="utf-8")

# ReplayMod 1.21.x exposes the standard MixinExtras package, not its old relocated namespace.
mixin_file = root / "src/main/java/com/igrium/replayfps/core/mixin/FullReplaySenderMixin.java"
if mixin_file.exists():
    mixin_text = mixin_file.read_text(encoding="utf-8")
    mixin_text = mixin_text.replace(
        "com.replaymod.lib.com.llamalad7.mixinextras.injector.ModifyExpressionValue",
        "com.llamalad7.mixinextras.injector.ModifyExpressionValue"
    )
    mixin_file.write_text(mixin_text, encoding="utf-8")

# 1.21 Identifier factory migration. Use a direct token replacement so every
# constructor shape (literal, variable, and namespace/path) is covered.
for f in (root / "src/main/java").rglob("*.java"):
    source = f.read_text(encoding="utf-8")
    source = source.replace("new Identifier(", "Identifier.of(")
    f.write_text(source, encoding="utf-8")

# GameRenderer.render changed in 1.21.1 from (float, long, boolean)
# to (RenderTickCounter, boolean). Keep both hooks and their original logic,
# but update their callback descriptors to match the new target method.
renderer = root / "src/main/java/com/igrium/replayfps/core/mixin/GameRendererMixin.java"
if renderer.exists():
    source = renderer.read_text(encoding="utf-8")
    source = source.replace(
        "import net.minecraft.client.render.GameRenderer;",
        "import net.minecraft.client.render.GameRenderer;\nimport net.minecraft.client.render.RenderTickCounter;"
    )
    old_start = "void replayfps$onStartRender(float tickDelta, long startTime, boolean tick, CallbackInfo ci)"
    new_start = "void replayfps$onStartRender(RenderTickCounter tickCounter, boolean tick, CallbackInfo ci)"
    old_end = "void replayfps$onEndRender(float tickDelta, long startTime, boolean tick, CallbackInfo ci)"
    new_end = "void replayfps$onEndRender(RenderTickCounter tickCounter, boolean tick, CallbackInfo ci)"
    if old_start not in source or old_end not in source:
        raise SystemExit("Unexpected upstream GameRendererMixin signatures; refusing an unsafe partial patch")
    source = source.replace(old_start, new_start).replace(old_end, new_end)
    renderer.write_text(source, encoding="utf-8")

# Minecraft 1.21.1 API migrations.
equipment = root / "src/main/java/com/igrium/replayfps/game/networking/redirector/EntityEquipmentUpdateRedirector.java"
if equipment.exists():
    source = equipment.read_text(encoding="utf-8").replace("packet.getId()", "packet.getEntityId()")
    equipment.write_text(source, encoding="utf-8")

recording = root / "src/main/java/com/igrium/replayfps/core/recording/ClientRecordingModule.java"
if recording.exists():
    source = recording.read_text(encoding="utf-8").replace(
        "renderContext.tickDelta()", "renderContext.tickCounter().getTickDelta(false)"
    )
    recording.write_text(source, encoding="utf-8")

chat = root / "src/main/java/com/igrium/replayfps/core/mixin/ChatHudMixin.java"
if chat.exists():
    source = chat.read_text(encoding="utf-8")
    source = source.replace(
        "addMessage(Lnet/minecraft/text/Text;Lnet/minecraft/network/message/MessageSignatureData;ILnet/minecraft/client/gui/hud/MessageIndicator;Z)V",
        "addMessage(Lnet/minecraft/text/Text;Lnet/minecraft/network/message/MessageSignatureData;Lnet/minecraft/client/gui/hud/MessageIndicator;)V"
    )
    source = source.replace(
        "Text message, MessageSignatureData signature, int ticks, MessageIndicator indicator, boolean refresh, CallbackInfo ci",
        "Text message, MessageSignatureData signature, MessageIndicator indicator, CallbackInfo ci"
    )
    chat.write_text(source, encoding="utf-8")

(root / "src/main/java/com/igrium/replayfps/core/networking/FakePacketManager.java").write_text("""package com.igrium.replayfps.core.networking;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import com.igrium.replayfps.core.mixin.ClientConnectionAccessor;
import com.igrium.replayfps.core.networking.event.FakePacketRegistrationCallback;
import com.igrium.replayfps.core.playback.ClientCapPlayer;
import com.igrium.replayfps.core.playback.ClientPlaybackModule;
import com.igrium.replayfps.core.util.PlaybackUtils;
import com.mojang.logging.LogUtils;
import io.netty.channel.Channel;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.network.ClientPlayNetworkHandler;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.network.packet.CustomPayload;
import net.minecraft.network.packet.Packet;
import net.minecraft.network.packet.s2c.common.CustomPayloadS2CPacket;
import net.minecraft.util.Identifier;

public final class FakePacketManager {
    public enum SpectatorRule { APPLY, SKIP }
    private final MinecraftClient client;
    private final ClientPlaybackModule module;
    private final ClientCapPlayer clientCap;
    private final Map<Identifier, RegisteredHandler<?>> handlers = Collections.synchronizedMap(new HashMap<>());
    private final Map<Identifier, SpectatorRule> spectatorRules = Collections.synchronizedMap(new HashMap<>());
    public Map<Identifier, SpectatorRule> getSpectatorRules() { return spectatorRules; }
    public FakePacketManager(MinecraftClient client, ClientPlaybackModule module, ClientCapPlayer clientCap) {
        this.client = client; this.module = module; this.clientCap = clientCap;
    }
    public void initReceivers() { FakePacketRegistrationCallback.EVENT.invoker().register(this); }
    public boolean processPacket(CustomPayload payload) {
        Identifier id = payload.getId().id();
        if (!"replayfps".equals(id.getNamespace())) return false;
        RegisteredHandler<?> handler = handlers.get(id);
        if (handler == null) return true;
        client.execute(() -> {
            var playerOpt = module.getLocalPlayer();
            if (playerOpt.isEmpty()) return;
            PlayerEntity player = playerOpt.get();
            SpectatorRule rule = spectatorRules.getOrDefault(id, SpectatorRule.APPLY);
            if (client.getCameraEntity() != player && rule != SpectatorRule.APPLY) return;
            try { handler.handle(payload, module, clientCap, player); }
            catch (Throwable ex) { LogUtils.getLogger().error("Error handling ReplayFPS payload: " + id, ex); }
        });
        return true;
    }
    public <T extends CustomPayload> void registerReceiver(CustomPayload.Id<T> id, Class<T> payloadClass, FakePacketHandler<T> handler) {
        handlers.put(id.id(), new RegisteredHandler<>(payloadClass, handler));
    }
    public <T extends CustomPayload> void addSpectatorRule(CustomPayload.Id<T> id, SpectatorRule rule) {
        spectatorRules.put(id.id(), Objects.requireNonNull(rule));
    }
    public interface FakePacketHandler<T extends CustomPayload> {
        void handle(T packet, ClientPlaybackModule module, ClientCapPlayer clientCap, PlayerEntity localPlayer);
    }
    private record RegisteredHandler<T extends CustomPayload>(Class<T> payloadClass, FakePacketHandler<T> handler) {
        void handle(CustomPayload payload, ClientPlaybackModule module, ClientCapPlayer cap, PlayerEntity player) {
            handler.handle(payloadClass.cast(payload), module, cap, player);
        }
    }
    public static void injectFakePacket(CustomPayload payload) { injectPacket(new CustomPayloadS2CPacket(payload)); }
    public static void injectPacket(Packet<?> packet) {
        MinecraftClient client = MinecraftClient.getInstance();
        ClientPlayNetworkHandler networkHandler = client.getNetworkHandler();
        if (networkHandler == null) throw new IllegalStateException("Packets can only be injected while a game is active.");
        if (PlaybackUtils.isPlayingReplay()) return;
        Channel channel = ((ClientConnectionAccessor) networkHandler.getConnection()).replayfps$getChannel();
        if (channel.eventLoop().inEventLoop()) channel.pipeline().fireChannelRead(packet);
        else channel.eventLoop().execute(() -> channel.pipeline().fireChannelRead(packet));
    }
}
""", encoding="utf-8")

(root / "src/main/java/com/igrium/replayfps/game/networking/fake_packet/UpdateSelectedSlotFakePacket.java").write_text("""package com.igrium.replayfps.game.networking.fake_packet;
import com.igrium.replayfps.core.networking.FakePacketManager;
import com.igrium.replayfps.core.playback.ClientCapPlayer;
import com.igrium.replayfps.core.playback.ClientPlaybackModule;
import com.igrium.replayfps.game.event.ClientPlayerEvents;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.network.RegistryByteBuf;
import net.minecraft.network.codec.PacketCodec;
import net.minecraft.network.packet.CustomPayload;
import net.minecraft.util.Identifier;
public record UpdateSelectedSlotFakePacket(int slot) implements CustomPayload {
    public static final Id<UpdateSelectedSlotFakePacket> ID = new Id<>(Identifier.of("replayfps", "update_slot"));
    public static final PacketCodec<RegistryByteBuf, UpdateSelectedSlotFakePacket> CODEC = PacketCodec.of(UpdateSelectedSlotFakePacket::write, UpdateSelectedSlotFakePacket::new);
    public UpdateSelectedSlotFakePacket(RegistryByteBuf buf) { this(buf.readVarInt()); }
    private void write(RegistryByteBuf buf) { buf.writeVarInt(slot); }
    @Override public Id<? extends CustomPayload> getId() { return ID; }
    public static void apply(UpdateSelectedSlotFakePacket packet, ClientPlaybackModule module, ClientCapPlayer cap, PlayerEntity player) {
        player.getInventory().selectedSlot = packet.slot();
    }
    public static void registerListener() {
        ClientPlayerEvents.SELECT_SLOT.register((inventory, slot) -> {
            if (!inventory.player.getWorld().isClient) return;
            FakePacketManager.injectFakePacket(new UpdateSelectedSlotFakePacket(slot));
        });
    }
}
""", encoding="utf-8")

(root / "src/main/java/com/igrium/replayfps/game/networking/fake_packet/SetGamemodeFakePacket.java").write_text("""package com.igrium.replayfps.game.networking.fake_packet;
import com.igrium.replayfps.core.networking.FakePacketManager;
import com.igrium.replayfps.core.playback.ClientCapPlayer;
import com.igrium.replayfps.core.playback.ClientPlaybackModule;
import com.igrium.replayfps.game.event.ClientJoinedWorldEvent;
import com.igrium.replayfps.game.event.ClientPlayerEvents;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.network.RegistryByteBuf;
import net.minecraft.network.codec.PacketCodec;
import net.minecraft.network.packet.CustomPayload;
import net.minecraft.util.Identifier;
import net.minecraft.world.GameMode;
public record SetGamemodeFakePacket(GameMode gamemode) implements CustomPayload {
    public static final Id<SetGamemodeFakePacket> ID = new Id<>(Identifier.of("replayfps", "set_gamemode"));
    public static final PacketCodec<RegistryByteBuf, SetGamemodeFakePacket> CODEC = PacketCodec.of(SetGamemodeFakePacket::write, SetGamemodeFakePacket::new);
    public SetGamemodeFakePacket(RegistryByteBuf buf) { this(GameMode.byId(buf.readVarInt())); }
    private void write(RegistryByteBuf buf) { buf.writeVarInt(gamemode.getId()); }
    @Override public Id<? extends CustomPayload> getId() { return ID; }
    public static void apply(SetGamemodeFakePacket packet, ClientPlaybackModule module, ClientCapPlayer cap, PlayerEntity player) {
        module.setHudGamemode(packet.gamemode());
    }
    public static void registerListener() {
        ClientPlayerEvents.SET_GAMEMODE.register((player, oldMode, newMode) ->
                FakePacketManager.injectFakePacket(new SetGamemodeFakePacket(newMode)));
        ClientJoinedWorldEvent.EVENT.register((client, world) ->
                FakePacketManager.injectFakePacket(new SetGamemodeFakePacket(client.interactionManager.getCurrentGameMode())));
    }
}
""", encoding="utf-8")

(root / "src/main/java/com/igrium/replayfps/game/networking/fake_packet/UpdateHotbarFakePacket.java").write_text("""package com.igrium.replayfps.game.networking.fake_packet;
import com.igrium.replayfps.core.networking.FakePacketManager;
import com.igrium.replayfps.core.playback.ClientCapPlayer;
import com.igrium.replayfps.core.playback.ClientPlaybackModule;
import com.igrium.replayfps.game.event.InventoryModifiedEvent;
import it.unimi.dsi.fastutil.ints.Int2ObjectArrayMap;
import it.unimi.dsi.fastutil.ints.Int2ObjectMap;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.item.ItemStack;
import net.minecraft.network.RegistryByteBuf;
import net.minecraft.network.codec.PacketCodec;
import net.minecraft.network.packet.CustomPayload;
import net.minecraft.util.Identifier;
public final class UpdateHotbarFakePacket implements CustomPayload {
    public static final Id<UpdateHotbarFakePacket> ID = new Id<>(Identifier.of("replayfps", "update_hotbar"));
    public static final PacketCodec<RegistryByteBuf, UpdateHotbarFakePacket> CODEC = PacketCodec.of(UpdateHotbarFakePacket::write, UpdateHotbarFakePacket::new);
    public final Int2ObjectMap<ItemStack> map;
    public UpdateHotbarFakePacket(Int2ObjectMap<ItemStack> map) { this.map = map; }
    public UpdateHotbarFakePacket(RegistryByteBuf buf) {
        int size = buf.readVarInt();
        map = new Int2ObjectArrayMap<>(size);
        for (int i = 0; i < size; i++) {
            int slot = buf.readVarInt();
            map.put(slot, ItemStack.OPTIONAL_PACKET_CODEC.decode(buf));
        }
    }
    private void write(RegistryByteBuf buf) {
        buf.writeVarInt(map.size());
        map.forEach((slot, stack) -> {
            buf.writeVarInt(slot);
            ItemStack.OPTIONAL_PACKET_CODEC.encode(buf, stack);
        });
    }
    @Override public Id<? extends CustomPayload> getId() { return ID; }
    public static void apply(UpdateHotbarFakePacket packet, ClientPlaybackModule module, ClientCapPlayer cap, PlayerEntity player) {
        packet.map.forEach((slot, stack) -> player.getInventory().setStack(slot, stack));
    }
    public static void registerListener() {
        InventoryModifiedEvent.EVENT.register((inventory, map) -> {
            if (!inventory.player.getWorld().isClient) return;
            FakePacketManager.injectFakePacket(new UpdateHotbarFakePacket(map));
        });
    }
}
""", encoding="utf-8")

(root / "src/main/java/com/igrium/replayfps/game/networking/DefaultFakePackets.java").write_text("""package com.igrium.replayfps.game.networking;
import com.igrium.replayfps.core.networking.event.FakePacketRegistrationCallback;
import com.igrium.replayfps.game.networking.fake_packet.SetGamemodeFakePacket;
import com.igrium.replayfps.game.networking.fake_packet.UpdateHotbarFakePacket;
import com.igrium.replayfps.game.networking.fake_packet.UpdateSelectedSlotFakePacket;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
public final class DefaultFakePackets {
    public static void registerDefaults() {
        PayloadTypeRegistry.playS2C().register(UpdateHotbarFakePacket.ID, UpdateHotbarFakePacket.CODEC);
        PayloadTypeRegistry.playS2C().register(UpdateSelectedSlotFakePacket.ID, UpdateSelectedSlotFakePacket.CODEC);
        PayloadTypeRegistry.playS2C().register(SetGamemodeFakePacket.ID, SetGamemodeFakePacket.CODEC);
        FakePacketRegistrationCallback.EVENT.register(manager -> {
            manager.registerReceiver(UpdateHotbarFakePacket.ID, UpdateHotbarFakePacket.class, UpdateHotbarFakePacket::apply);
            manager.registerReceiver(UpdateSelectedSlotFakePacket.ID, UpdateSelectedSlotFakePacket.class, UpdateSelectedSlotFakePacket::apply);
            manager.registerReceiver(SetGamemodeFakePacket.ID, SetGamemodeFakePacket.class, SetGamemodeFakePacket::apply);
        });
        UpdateHotbarFakePacket.registerListener();
        UpdateSelectedSlotFakePacket.registerListener();
        SetGamemodeFakePacket.registerListener();
    }
}
""", encoding="utf-8")

playback = root / "src/main/java/com/igrium/replayfps/core/playback/ClientPlaybackModule.java"
s = playback.read_text(encoding="utf-8")
s = s.replace("import com.igrium.replayfps.core.networking.event.CustomPacketReceivedEvent;\n", "")
s = s.replace("import net.fabricmc.fabric.impl.networking.payload.ResolvablePayload;\n", "")
start = s.find("    { CustomPacketReceivedEvent.EVENT.register(this::onCustomPacketReceived); }")
if start >= 0:
    end = s.find("    { PacketReceivedEvent.EVENT.register(this::onPacketReceived); }", start)
    if end < 0: raise SystemExit("Could not find next packet event registration")
    s = s[:start] + s[end:]
old = "    private boolean onPacketReceived(Packet<?> packet, PacketListener l) {\n        if (currentPlayer == null || client.world == null) return false;"
new = """    private boolean onPacketReceived(Packet<?> packet, PacketListener l) {
        if (packet instanceof net.minecraft.network.packet.s2c.common.CustomPayloadS2CPacket customPacket
                && fakePacketManager != null && fakePacketManager.processPacket(customPacket.payload())) {
            return true;
        }
        if (currentPlayer == null || client.world == null) return false;"""
if old not in s: raise SystemExit("Could not locate playback packet handler")
playback.write_text(s.replace(old, new), encoding="utf-8")

for rel in [
    "src/main/java/com/igrium/replayfps/core/mixin/AbstractChanneledNetworkAddonMixin.java",
    "src/main/java/com/igrium/replayfps/core/networking/event/CustomPacketReceivedEvent.java",
]:
    p = root / rel
    if p.exists(): p.unlink()

for rel in ["src/main/resources/replayfps.mixins.json", "src/main/resources/replayfps.mixins.gameplay.json"]:
    p = root / rel
    data = json.loads(p.read_text(encoding="utf-8"))
    data["compatibilityLevel"] = "JAVA_21"
    if rel.endswith("replayfps.mixins.json"):
        data["mixins"] = [name for name in data.get("mixins", []) if name != "AbstractChanneledNetworkAddonMixin"]
    p.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")

meta_file = root / "src/main/resources/fabric.mod.json"
meta = json.loads(meta_file.read_text(encoding="utf-8"))
meta["version"] = "$" + "{version}"
meta["name"] = "ReplayFPS"
meta["description"] = "Captures high-frequency first-person camera data for smoother ReplayMod playback."
meta["license"] = "MIT"
meta["depends"] = {
    "fabricloader": ">=0.16.0",
    "minecraft": "~1.21.1",
    "java": ">=21",
    "fabric-api": "*",
    "replaymod": ">=1.21-2.6.20",
    "cloth-config": ">=15.0.0"
}
meta.pop("suggests", None)
meta_file.write_text(json.dumps(meta, indent=4) + "\n", encoding="utf-8")

viewer = root / "ccap_viewer"
if viewer.exists(): shutil.rmtree(viewer)
print("Prepared ReplayFPS source for Minecraft 1.21.1 / Java 21")
